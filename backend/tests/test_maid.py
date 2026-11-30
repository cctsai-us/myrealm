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
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 5, "reason": "第一杯紅茶", "player_id": str(pid)}, headers=admin_h)
    assert r.json() == {"trust": 5}
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": -9, "reason": "測試扣到底", "player_id": str(pid)}, headers=admin_h)
    assert r.json() == {"trust": 0}                                  # never below 0
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 0, "reason": "x", "player_id": str(pid)}, headers=admin_h)
    assert r.status_code == 400
    with SessionLocal() as db:
        ev = db.scalars(select(MaidTrustEvent).where(MaidTrustEvent.player_maid_id == uuid.UUID(pmid))
                        .order_by(MaidTrustEvent.at, MaidTrustEvent.id)).all()
        assert [(e.delta, e.trust_after) for e in ev] == [(5, 5), (-9, 0)]
        assert db.get(PlayerMaid, uuid.UUID(pmid)).trust == 0
    hist = client.get(f"/api/v1/admin/maids/{pmid}/trust", params={"player_id": str(pid)}, headers=admin_h).json()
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
    r = client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": other, "player_id": str(pid)}, headers=admin_h)
    assert r.status_code == 409
    client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": a, "wear": True, "player_id": str(pid)}, headers=admin_h)
    client.post(f"/api/v1/admin/maids/{pmid}/outfits", json={"outfit_code": b, "player_id": str(pid)}, headers=admin_h)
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


# ---------- era maids (CC 2026-11-26): era.json maids.list + figures with maid {} through add_roll ----------

LOOK = {"height": "short", "body_type": "slender", "face": "round", "eye_shape": "almond", "eye_color": "dark_gray",
        "brows": "soft_arch", "skin": "cool_fair", "hair_length": "bob", "hair_texture": "slight_wave",
        "hair_color": "dark_brown", "hair_style": "blunt_bangs", "mole": "left_under_eye", "features": "dimples",
        "accessories": "none", "signature_color": "rose"}                  # codes of templates/maid/traits.json


@pytest.fixture
def era_tpl(admin_h, put_setting, tmp_path, monkeypatch, players):
    """A test era (2 Events), its era.json template in a temp folder, a fake Redis queue and a player.
    Yields (code, q, player_id, post) - post(**body) calls the API for that player. Deleted after."""
    import json
    from controller import outfit_render
    from model.era import Era, Site
    put_setting("new_maid_prompt", "mm25d, {look}, wearing {uniform}")
    put_setting("new_maid_negative", "lowres")
    code, scode = tkey("e"), tkey("s")
    assert client.put(f"/api/v1/admin/eras/{code}", json={"no": 996, "region": "japan", "name": {"zh": "測"}},
                      headers=admin_h).status_code == 200
    assert client.put(f"/api/v1/admin/sites/{scode}", headers=admin_h, json={"era": {"id": code}, "no": 1,
        "name": {"zh": "測"}, "events": [{"no": 1, "title": {"zh": "一"}}, {"no": 2, "title": {"zh": "二"}}]}).status_code == 200
    tpl = {"id": code, "outfit": {"dress_code": {"women": ["test kosode"], "negative": "zipper"},
                                  "normal": [{"id": "n1", "zh": "測常一", "en": "test robe one", "for": "maid", "weight": 1},
                                             {"id": "n2", "zh": "測常二", "en": "test robe two", "for": "maid", "weight": 1},
                                             {"id": "n3", "zh": "男用", "en": "test man kosode", "for": "man", "weight": 9}],
                                  "battle_suits": [{"id": "s1", "zh": "測甲", "en": "test suit one", "for": "maid", "weight": 1},
                                                   {"id": "s2", "zh": "測乙", "en": "test suit two", "for": "maid", "weight": 1},
                                                   {"id": "s3", "zh": "竊賊用", "en": "thief suit", "for": "bandit", "weight": 9}],
                                  "figures": {"oichi_t": {"zh": "測打掛", "en": "test uchikake", "age": {"zh": "30", "en": "test lady around 30"}}}},
           "maids": {"list": [{"id": "maid_t1", "name": {"zh": "小春"}, "site": scode, "event_no": 1, "height_cm": 152, **LOOK},
                              {"id": "maid_t2", "name": {"zh": "千早"}, "site": scode, "event_no": 2,
                               **{**LOOK, "hair_color": "pink"}}]},
           "figures": {"oichi_t": {"id": "oichi_t", "name": "測試阿市", "maid": {**LOOK, "hair_color": "jet_black"}},
                       "nobu_t": {"id": "nobu_t", "name": "測試信長"}}}
    (tmp_path / code).mkdir()
    (tmp_path / code / "era.json").write_text(json.dumps(tpl, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(outfit_render, "ERAS", tmp_path)
    q: list = []
    monkeypatch.setattr(outfit_render, "get_redis", lambda: type("R", (), {"rpush": lambda self, k, v: q.append(v)})())
    _, pid = players()

    def post(**body):                                                # one call for this player
        return client.post(f"/api/v1/admin/eras/{code}/maids", json={"player_id": str(pid), **body}, headers=admin_h)
    yield code, q, pid, post
    with SessionLocal() as db:
        e = db.scalars(select(Era).where(Era.code == code)).one()
        db.execute(delete(Maid).where(Maid.era_id == e.id))
        db.execute(delete(Site).where(Site.era_id == e.id))
        db.delete(e)
        db.commit()


def _place(code):                                                    # the test site and its 2 Events
    from model.era import Era, Event, Site
    with SessionLocal() as db:
        e = db.scalars(select(Era).where(Era.code == code)).one()
        st = db.scalars(select(Site).where(Site.era_id == e.id)).one()
        return st, db.scalars(select(Event).where(Event.site_id == st.id).order_by(Event.no)).all()


def test_era_maids_whole_era_then_skip(era_tpl):
    code, q, pid, post = era_tpl
    r = post()
    assert r.status_code == 200, r.text
    ids = r.json()["maids"]
    assert len(ids) == 3 and len(r.json()["queued"]) == 3 == len(q)  # 2 Events + 1 figure maid
    st, evs = _place(code)
    with SessionLocal() as db:
        ms = [db.get(Maid, uuid.UUID(i)) for i in ids]
        assert [(m.site_id, m.event_id) for m in ms] == [(st.id, evs[0].id), (st.id, evs[1].id), (None, None)]
        assert ms[2].kind == "famous" and ms[2].famous_code == "oichi_t"
        assert all(m.player_id == pid and m.era_id == ms[0].era_id and m.archetype in ("cand1", "cand2", "cand3", "cand4")
                   for m in ms)                                      # every maid: player + era
    assert post().json()["maids"] == []                              # this player has them all: nothing new


def test_era_maids_another_player_gets_her_own(era_tpl, players, admin_h):
    code, q, pid, post = era_tpl
    assert len(post().json()["maids"]) == 3
    _, pid2 = players()                                              # a second player
    r = client.post(f"/api/v1/admin/eras/{code}/maids", json={"player_id": str(pid2)}, headers=admin_h)
    assert r.status_code == 200 and len(r.json()["maids"]) == 3      # her own 3, not skipped
    with SessionLocal() as db:
        assert {db.get(Maid, uuid.UUID(i)).player_id for i in r.json()["maids"]} == {pid2}


def test_era_maids_sids_are_8_letters(era_tpl, admin_h):
    import re
    code, *_ = era_tpl
    st, evs = _place(code)
    for x in (st, *evs):
        assert re.fullmatch("[A-Za-z]{8}", x.sid)
    assert len({st.sid, *(e.sid for e in evs)}) == 3                 # all different
    site = client.get(f"/api/v1/admin/sites/by-id/{st.id}", headers=admin_h).json()
    assert site["sid"] == st.sid and site["era"]["sid"] and [e["sid"] for e in site["events"]] == [e.sid for e in evs]


def test_era_maids_by_event_and_by_site(era_tpl):
    code, q, pid, post = era_tpl
    st, evs = _place(code)
    r = post(event=evs[1].sid).json()                                # one Event: her maid only
    with SessionLocal() as db:
        assert [db.get(Maid, uuid.UUID(i)).event_id for i in r["maids"]] == [evs[1].id]
    r = post(site=st.sid).json()                                     # the site: the other Event only (no figures)
    with SessionLocal() as db:
        assert [db.get(Maid, uuid.UUID(i)).event_id for i in r["maids"]] == [evs[0].id]
    assert len(q) == 2


def test_era_maids_scope_errors(era_tpl):
    code, q, pid, post = era_tpl
    st, evs = _place(code)
    assert post(site=st.sid, event=evs[0].sid).status_code == 400    # one scope at a time
    assert post(event="ZZZZZZZZ").status_code == 404                 # unknown sid
    assert post(event="abc").status_code == 422                      # not 8 letters
    assert client.post(f"/api/v1/admin/eras/{code}/maids", json={"player_id": str(uuid.uuid4())},
                       headers={"X-Admin-Key": "x"}).status_code in (401, 403)   # admin only
    assert post(maid_id=str(uuid.uuid4())).status_code == 404        # not this player's maid
    assert q == []


def test_era_maids_redraw(era_tpl, players, admin_h):
    import json
    code, q, pid, post = era_tpl
    ids = post().json()["maids"]
    with SessionLocal() as db:
        before = db.get(Maid, uuid.UUID(ids[0])).look
    r = post(maid_id=ids[0]).json()                                  # draw her again
    assert r["maids"] == [] and r["redrawn"] == ids[0] and len(q) == 4
    assert json.loads(q[-1])["maid_id"] == ids[0]                    # a new job for the same maid
    with SessionLocal() as db:
        assert db.get(Maid, uuid.UUID(ids[0])).look == before        # same traits
    _, pid2 = players()                                              # someone else's maid: refused
    r = client.post(f"/api/v1/admin/eras/{code}/maids", json={"player_id": str(pid2), "maid_id": ids[0]}, headers=admin_h)
    assert r.status_code == 404


def test_era_maids_traits_are_the_templates(era_tpl):
    code, q, pid, post = era_tpl
    ids = post().json()["maids"]
    want = [LOOK, {**LOOK, "hair_color": "pink"}, {**LOOK, "hair_color": "jet_black"}]
    with SessionLocal() as db:
        for i, w in zip(ids, want):
            m = db.get(Maid, uuid.UUID(i))
            assert {k: v["id"] for k, v in m.look.items() if k in w} == w   # every one of the 15 traits


def test_era_maids_clothes_come_from_outfit_normal(era_tpl):
    import json
    code, q, pid, post = era_tpl
    post()
    fig = json.loads(q[-1])                                          # oichi_t: her own outfit and age
    assert fig["suit"] is None and fig["prompt"].endswith("wearing test uchikake") and "test lady around 30" in fig["prompt"]
    for v in map(json.loads, q[:-1]):                                # the two Event maids
        assert v["suit"] in ("n1", "n2")                             # everyday maid clothes (never the man's, never battle)
        assert v["prompt"].endswith("wearing " + {"n1": "test robe one", "n2": "test robe two"}[v["suit"]])   # its own words
        assert "test kosode" not in v["prompt"] and v["negative"] == "lowres, zipper"   # + outfit.dress_code.negative


@pytest.mark.parametrize("pool,other", [("battle_suits", "bandit"), ("normal", "man")])
def test_era_maids_without_maid_suits_make_nothing(era_tpl, pool, other):
    import json
    from controller import outfit_render
    code, q, pid, post = era_tpl
    p = outfit_render.ERAS / code / "era.json"
    tpl = json.loads(p.read_text(encoding="utf-8"))
    tpl["outfit"][pool] = [x for x in tpl["outfit"][pool] if x["for"] == other]   # no maid entry left in this pool
    p.write_text(json.dumps(tpl, ensure_ascii=False), encoding="utf-8")
    r = post()
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.no_outfit"
    assert q == []                                                   # nothing queued
    with SessionLocal() as db:
        from model.era import Era
        e = db.scalars(select(Era).where(Era.code == code)).one()
        assert db.scalars(select(Maid).where(Maid.era_id == e.id)).first() is None   # nothing made


def test_era_maids_prompt_is_look_prompt_with_era_height(era_tpl):
    """{look} is gen_personas.look_prompt of her row (age and expression from her persona); height in cm from era.json."""
    import json
    code, q, pid, post = era_tpl
    ids = post().json()["maids"]
    with SessionLocal() as db:
        m = db.get(Maid, uuid.UUID(ids[0]))                          # maid_t1
        look = personas.gen().look_prompt({"look": m.look, **m.profile})
        assert m.look["height"]["cm_value"] == 152 and m.height_cm == 152 and "(152 cm)" in look
        assert m.profile["expression"]["en"] in look and m.profile["age"]["en"] in look
    v = json.loads(q[0])
    assert v["prompt"] == f"mm25d, {look}, wearing " + {"n1": "test robe one", "n2": "test robe two"}[v["suit"]]   # exactly the template


def test_era_maids_pools(era_tpl):
    """Regular maid: normal = outfit.normal, battle = outfit.battle_suits (maid only); figure maid: normal = her own
    + outfit.normal, battle = the same outfit.battle_suits as regular maids."""
    code, q, pid, post = era_tpl
    r = post().json()
    pools = [r["pools"][i] for i in r["maids"]]                      # 2 Event maids, then oichi_t
    for x in pools[:2]:
        assert x == {"normal": ["n1", "n2"], "battle": ["s1", "s2"]}
    assert pools[2] == {"normal": ["oichi_t", "n1", "n2"], "battle": ["s1", "s2"]}


# ---------- every maid call checks a valid player; no player_id = setting super_player_id (CC 2026-11-27) ----------

def test_era_maids_default_to_the_super_player(era_tpl, admin_h, put_setting):
    code, q, pid, post = era_tpl
    put_setting("super_player_id", str(pid))                         # this test's player is the super player
    r = client.post(f"/api/v1/admin/eras/{code}/maids", json={}, headers=admin_h)   # no player_id
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert {db.get(Maid, uuid.UUID(i)).player_id for i in r.json()["maids"]} == {pid}   # all hers


def test_no_player_and_no_super_player_is_400(era_tpl, admin_h, put_setting):
    code, q, pid, post = era_tpl
    put_setting("super_player_id", "not a uuid")                     # unusable setting: never guess
    r = client.post(f"/api/v1/admin/eras/{code}/maids", json={}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]["code"]) == (400, "player.required")
    assert q == []                                                   # nothing queued


def test_suspended_player_is_403(era_tpl, players):
    from model.player import Player
    code, q, pid, post = era_tpl
    with SessionLocal() as db:                                       # this test's player only
        db.get(Player, pid).status = "suspended"
        db.commit()
    r = post()
    assert (r.status_code, r.json()["detail"]["code"]) == (403, "player.inactive") and q == []


def test_other_players_maid_is_404(players, admin_h):
    h, pid, pmid = _chosen(players)                                  # her maid
    _, other = players()                                             # someone else
    for r in (client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 1, "reason": "x", "player_id": str(other)}, headers=admin_h),
              client.get(f"/api/v1/admin/maids/{pmid}/trust", params={"player_id": str(other)}, headers=admin_h)):
        assert (r.status_code, r.json()["detail"]["code"]) == (404, "maid.not_found")
    r = client.post(f"/api/v1/admin/maids/{pmid}/trust", json={"delta": 1, "reason": "x", "player_id": str(uuid.uuid4())}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]["code"]) == (404, "player.not_found")
