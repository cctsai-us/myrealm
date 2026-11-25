"""Maids: candidates rolled with gen_personas.roll_set, choose + name (length, word list), trust, outfits.
Fake LINE; touches only rows it created (players by id, words/outfits by their unique test keys)."""
import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from conftest import tkey
from core.database import SessionLocal
from main import api
from model.maid import (Maid, MaidCandidate, MaidCandidateSet, MaidOutfit, MaidTrustEvent, Outfit, PlayerMaid,
                        WordBlock)
from provider import personas

client = TestClient(api)


@pytest.fixture
def words(admin_h):
    """add(*words): put words on the block list; removed afterwards."""
    added: list[str] = []

    def add(*ws):
        r = client.post("/api/v1/admin/words", json={"words": list(ws), "note": "test"}, headers=admin_h)
        assert r.status_code == 200
        added.extend(ws)

    yield add
    for w in added:
        client.delete(f"/api/v1/admin/words/{w}", headers=admin_h)


@pytest.fixture
def outfits():
    codes: list[str] = []
    yield codes
    with SessionLocal() as db:                                       # this test's outfits and who got them
        ids = select(Outfit.id).where(Outfit.code.in_(codes))
        db.execute(delete(MaidOutfit).where(MaidOutfit.outfit_id.in_(ids)))
        db.execute(delete(Outfit).where(Outfit.code.in_(codes)))
        db.commit()


def test_candidates_offered_once_from_gen_personas(players):
    h, pid = players()
    r = client.get("/api/v1/maid/candidates", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "open" and len(body["candidates"]) == 4
    with SessionLocal() as db:                                       # read back: each maid is a gen_personas roll
        s = db.get(MaidCandidateSet, uuid.UUID(body["set_id"]))
        assert s.player_id == pid
        rows = db.scalars(select(MaidCandidate).where(MaidCandidate.set_id == s.id).order_by(MaidCandidate.slot)).all()
        assert [c.archetype for c in rows] == [p["archetype"] for p in personas.gen().load("personas.json")["personas"]]
        assert all(c.open for c in rows)
        for c, shown in zip(rows, body["candidates"]):
            m = db.get(Maid, c.maid_id)
            expect = next(x for x in personas.roll_set(m.source_seed)["maids"] if x["archetype"] == m.archetype)
            assert m.look == expect["look"] and m.about == expect["about"] and m.personality == expect["personality"]
            assert m.registry_no == expect["registry_no"] and m.image_seed == expect["image_seed"]
            assert m.profile["backstory"] == expect["backstory"] and m.height_cm == expect["look"]["height"]["cm_value"]
            assert shown["maid_id"] == str(m.id) and shown["id"] == str(c.id)
    uniq = personas.gen().load("traits.json")["unique_in_set"]       # unique_in_set holds across the four
    with SessionLocal() as db:
        looks = [db.get(Maid, uuid.UUID(c["maid_id"])).look for c in body["candidates"]]
    for k in uniq:
        assert len({lk[k]["id"] for lk in looks}) == 4, k
    for c in body["candidates"]:                                     # no secrets for the player
        assert "backstory" not in c and "cover" not in c["personality"] and "deepened" not in c["personality"]
    again = client.get("/api/v1/maid/candidates", headers=h).json()
    assert again["set_id"] == body["set_id"]                         # not offered twice


def test_concurrent_first_calls_make_one_set(players):
    h, pid = players()
    out = []
    ts = [threading.Thread(target=lambda: out.append(client.get("/api/v1/maid/candidates", headers=h))) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert all(r.status_code == 200 for r in out)
    assert len({r.json()["set_id"] for r in out}) == 1
    with SessionLocal() as db:
        assert len(db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == pid)).all()) == 1


def test_choose_name_rules(players, words, put_setting):
    h, pid = players()
    put_setting("maid_name_max_len", 8)
    bad = "zq" + uuid.uuid4().hex[:4]                                # a word only this test uses
    words(bad)
    cands = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"]
    cid = cands[1]["id"]

    r = client.get("/api/v1/maid", headers=h)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "maid.not_chosen"
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "   "}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "maid.bad_name_length"
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "一二三四五六七八九"}, headers=h)
    assert r.status_code == 400 and "8" in r.json()["detail"]["message"]
    full = bad.upper().translate({c: c + 0xFEE0 for c in range(0x21, 0x7F)})   # full-width, upper case: same word
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": f"小{full}"}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "maid.bad_name_word"
    with SessionLocal() as db:                                       # checked before anything is written
        assert db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == pid)).first() is None

    other_h, _ = players()                                           # someone else's candidate
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "小月"}, headers=other_h)
    assert r.status_code == 404

    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "  小 月  "}, headers=h)
    assert r.status_code == 200
    me = r.json()
    assert me["name"] == "小 月" and me["trust"] == 0 and me["maid"]["maid_id"] == cands[1]["maid_id"]
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cands[0]["id"], "name": "第二位"}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "maid.already_chosen"
    with SessionLocal() as db:                                       # read back
        pm = db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == pid)).one()
        assert pm.name == "小 月" and str(pm.maid_id) == cands[1]["maid_id"] and pm.is_active and pm.chosen_at > 0
        assert not any(c.open for c in db.scalars(select(MaidCandidate).where(MaidCandidate.player_id == pid)))
        s = db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == pid)).one()
        assert s.status == "chosen"
    cands = client.get("/api/v1/maid/candidates", headers=h).json()
    assert cands["status"] == "chosen" and [c["chosen"] for c in cands["candidates"]] == [False, True, False, False]
    assert client.get("/api/v1/maid", headers=h).json()["name"] == "小 月"


def test_words_admin(admin_h, words):
    w = "zw" + uuid.uuid4().hex[:4]
    assert client.post("/api/v1/admin/words", json={"words": [w]}).status_code == 401
    words(f" {w.upper()} ")                                          # stored normalized
    with SessionLocal() as db:
        assert db.scalars(select(WordBlock).where(WordBlock.word == w)).one().active
    assert any(x["word"] == w for x in client.get("/api/v1/admin/words", headers=admin_h).json())


def _chosen(players):
    h, pid = players()
    cid = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]["id"]
    r = client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "阿月"}, headers=h)
    assert r.status_code == 200
    return h, pid, r.json()["id"]


def test_trust_history(players, admin_h):
    h, pid, pmid = _chosen(players)
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 5, "reason": "第一杯紅茶"}, headers=admin_h)
    assert r.json() == {"trust": 5}
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": -9, "reason": "測試扣到底"}, headers=admin_h)
    assert r.json() == {"trust": 0}                                  # never below 0
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 0, "reason": "x"}, headers=admin_h)
    assert r.status_code == 400
    with SessionLocal() as db:
        ev = db.scalars(select(MaidTrustEvent).where(MaidTrustEvent.player_maid_id == uuid.UUID(pmid))
                        .order_by(MaidTrustEvent.at, MaidTrustEvent.id)).all()
        assert [(e.delta, e.trust_after) for e in ev] == [(5, 5), (-9, 0)]
        assert db.get(PlayerMaid, uuid.UUID(pmid)).trust == 0
    hist = client.get(f"/api/v1/admin/maids/{pmid}/trust", headers=admin_h).json()
    assert hist["trust"] == 0 and len(hist["history"]) == 2
    assert client.get("/api/v1/maid", headers=h).json()["trust"] == 0


def test_outfits(players, admin_h, outfits):
    h, pid, pmid = _chosen(players)
    a, b, other = tkey("o"), tkey("o"), tkey("o")
    outfits.extend([a, b, other])
    r = client.put(f"/api/v1/admin/outfits/{a}", json={"name": "冬季外出服", "reference_path": "/x/a.png"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["name"] == "冬季外出服"
    client.put(f"/api/v1/admin/outfits/{b}", json={"name": "黑色女僕裝"}, headers=admin_h)
    client.put(f"/api/v1/admin/outfits/{other}", json={"name": "別人的衣服", "archetype": "nobody"}, headers=admin_h)
    assert client.put(f"/api/v1/admin/outfits/BAD", json={"name": "x"}, headers=admin_h).status_code == 400

    r = client.put("/api/v1/maid/outfit", json={"outfit_code": a}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "outfit.locked"
    r = client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": other}, headers=admin_h)
    assert r.status_code == 409
    client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": a, "wear": True}, headers=admin_h)
    client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": b}, headers=admin_h)
    r = client.put("/api/v1/maid/outfit", json={"outfit_code": b}, headers=h)
    assert r.status_code == 200
    worn = {o["code"]: o["worn"] for o in r.json()["outfits"]}
    assert worn == {a: False, b: True}


def test_reroll_limit(players, put_setting):
    put_setting("maid_reroll_max", 3)
    h, pid = players()
    first = client.get("/api/v1/maid/candidates", headers=h).json()
    assert first["roll_no"] == 1 and first["rerolls_left"] == 3
    seen = [first["set_id"]]
    for n in (2, 3, 4):                                              # three rerolls allowed
        r = client.post("/api/v1/maid/candidates/reroll", headers=h)
        assert r.status_code == 200 and r.json()["roll_no"] == n and r.json()["rerolls_left"] == 4 - n
        seen.append(r.json()["set_id"])
    r = client.post("/api/v1/maid/candidates/reroll", headers=h)     # the 4th reroll is refused
    assert r.status_code == 400 and r.json()["detail"]["code"] == "maid.reroll_limit"
    assert len(set(seen)) == 4 and client.get("/api/v1/maid/candidates", headers=h).json()["set_id"] == seen[-1]
    with SessionLocal() as db:                                       # read back: 4 sets, 16 candidates, one open
        sets = db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == pid)
                          .order_by(MaidCandidateSet.roll_no)).all()
        assert [(s.roll_no, s.status) for s in sets] == [(1, "rerolled"), (2, "rerolled"), (3, "rerolled"), (4, "open")]
        cands_db = db.scalars(select(MaidCandidate).where(MaidCandidate.player_id == pid)).all()
        assert len(cands_db) == 16 and sum(c.open for c in cands_db) == 4
        by_set = {}
        for c in cands_db:
            by_set.setdefault(c.set_id, set()).add(c.maid_id)
        for a_, b_ in zip(sets, sets[1:]):                           # a reroll never shows the same four again
            assert not (by_set[a_.id] & by_set[b_.id])
        old = db.scalars(select(MaidCandidate.id).where(MaidCandidate.set_id == sets[0].id)).first()
    r = client.post("/api/v1/maid/choose", json={"candidate_id": str(old), "name": "舊人"}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "maid.set_closed"
    cid = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]["id"]
    assert client.post("/api/v1/maid/choose", json={"candidate_id": cid, "name": "新人"}, headers=h).status_code == 200
    r = client.post("/api/v1/maid/candidates/reroll", headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "maid.set_closed"


def _state(maid_ids):
    with SessionLocal() as db:
        from controller import maid as mc
        st = {r["id"]: r["state"] for r in mc.pool(db, None, 1_000_000)}
    return [st[str(m)] for m in maid_ids]


def test_pool_reuse_taken_and_freed(players, put_setting, monkeypatch, fake_line):
    """Rerolled maids go back to the pool and are offered to someone else; a taken maid is never offered;
    deleting the player frees her."""
    from controller import maid as mc
    from model.player import Player

    put_setting("maid_reroll_max", 3)
    ha, pa = players("甲")
    first = client.get("/api/v1/maid/candidates", headers=ha).json()
    olds = [uuid.UUID(c["maid_id"]) for c in first["candidates"]]
    second = client.post("/api/v1/maid/candidates/reroll", headers=ha).json()
    assert _state(olds) == ["available"] * 4                          # back in the pool
    assert _state([c["maid_id"] for c in second["candidates"]]) == ["offered"] * 4

    real = mc._available                                             # put A's old four first in B's pool scan
    monkeypatch.setattr(mc, "POOL_SCAN", 1_000_000)
    monkeypatch.setattr(mc, "_available", lambda db, arc, ex: sorted(real(db, arc, ex), key=lambda m: m.id not in olds))
    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(Maid))
    hb, pb = players("乙")
    got = [uuid.UUID(c["maid_id"]) for c in client.get("/api/v1/maid/candidates", headers=hb).json()["candidates"]]
    assert got == olds                                               # the same maids, shown again to someone else
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Maid)) == before   # nothing new had to be rolled

    pick = second["candidates"][0]                                   # A takes one; nobody can be offered her
    assert client.post("/api/v1/maid/choose", json={"candidate_id": pick["id"], "name": "影"}, headers=ha).status_code == 200
    assert _state([pick["maid_id"]]) == ["taken"]
    assert _state([c["maid_id"] for c in second["candidates"][1:]]) == ["available"] * 3
    with SessionLocal() as db:
        assert db.get(Maid, uuid.UUID(pick["maid_id"])) not in mc._available(db, pick["archetype"], [])
        db.rollback()
        db.execute(delete(Player).where(Player.id == pa))            # A leaves the game
        db.commit()
    assert _state([pick["maid_id"]]) == ["available"]                # her maid can be chosen again


def test_admin_pool_needs_key(admin_h):
    assert client.get("/api/v1/admin/maids").status_code == 401
    assert client.get("/api/v1/admin/maids", params={"state": "taken", "limit": 5}, headers=admin_h).status_code == 200
