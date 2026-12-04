"""Maids after the key change (owner 12-04, 0055): game.maid.id = her 12-letter maid_id; each player's version of her
= game.player_maid, key (player_id, maid_id). Admin word list and pool; maids not in any era; ownership checks;
level up. Touches only rows it created (players by id, maids by their ids, words by their unique test keys);
global/maids.json is copied to tmp_path, never written."""
import shutil
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from core.database import SessionLocal
from main import api
from model.maid import Maid, MaidRepo, PlayerMaid, WordBlock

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
def maids():
    """ids of maids this test made; their player_maid rows and maid rows are removed afterwards."""
    ids: list[str] = []
    yield ids
    with SessionLocal() as db:
        db.execute(delete(PlayerMaid).where(PlayerMaid.maid_id.in_(ids)))
        db.execute(delete(Maid).where(Maid.id.in_(ids)))
        db.commit()


@pytest.fixture
def global_tmp(tmp_path, monkeypatch, put_setting):
    """global/maids.json + names + personas copied to tmp_path; era_figure.render stubbed
    (its settings and workflows are not in the throwaway DB)."""
    from controller import era_figure, outfit_render
    src = outfit_render.GLOBAL
    for f in ("maids.json", "names.json", "traits.json"):
        shutil.copy(src / f, tmp_path / f)
    shutil.copytree(src / "personas", tmp_path / "personas")
    monkeypatch.setattr(outfit_render, "GLOBAL", tmp_path)
    put_setting("new_maid_level", {"reg_maid": 1})                   # test-only values (restored after)
    put_setting("new_stat_range", [1, 10])
    put_setting("stamina_initial", 10)
    put_setting("season_months", {"spring": [3, 4, 5], "summer": [6, 7, 8], "autumn": [9, 10, 11], "winter": [12, 1, 2]})
    jobs = []

    def render(db, era, ids, yaws, lora, **kw):                      # era_figure.render: called, not run (its workflows are not here)
        assert era == era_figure.GLOBAL_ERA and kw["outfit_text"] and kw["prefix"] == "s1_"   # global maids: her outfit words, slot s1_era_front
        assert all(c in [x["id"] for x in outfit_render._g("maids.json")["list"]] for c in ids)   # she is in maids.json first
        jobs.extend({"figure_id": c, "maid_id": c, **(kw["job_extra"] or {})} for c in ids)
        return {"queued": [f"job-{c}" for c in ids]}
    monkeypatch.setattr(era_figure, "render", render)
    return jobs


def test_words_admin(admin_h, words):
    w = "zw" + uuid.uuid4().hex[:4]
    assert client.post("/api/v1/admin/words", json={"words": [w]}).status_code == 401
    words(f" {w.upper()} ")                                          # stored normalized
    with SessionLocal() as db:
        assert db.scalars(select(WordBlock).where(WordBlock.word == w)).one().active
    assert any(x["word"] == w for x in client.get("/api/v1/admin/words", headers=admin_h).json())


def test_admin_pool_needs_key(admin_h):
    assert client.get("/api/v1/admin/maids").status_code == 401
    assert client.get("/api/v1/admin/maids", params={"state": "taken", "limit": 5}, headers=admin_h).status_code == 200


def test_global_maid_key_is_her_12_letter_id(global_tmp, maids):
    """One new maid: maid.id = data.id (12 letters), no player_maid row (owner 12-04: a new maid has no player), the
    job carries the same id."""
    from controller import outfit_render
    with SessionLocal() as db:
        out = outfit_render.global_maids(db, 1)
    maids.extend(out["maids"])
    (mid,) = out["maids"]
    assert len(mid) == 12 and mid.isalpha()
    with SessionLocal() as db:
        m = db.get(Maid, mid)
        assert m is not None and m.data["id"] == mid and m.era_id is None
        pms = db.scalars(select(PlayerMaid).where(PlayerMaid.maid_id == mid)).all()
        assert pms == []                                             # nobody has hired her
    assert [(j["maid_id"], j["figure_id"]) for j in global_tmp] == [(mid, mid)]

def test_other_players_maid_is_404(global_tmp, players, maids, admin_h):
    """A maid this player does not have (player_maid) is 404 for team pictures; the old outfit / pose-set renders are
    gone (owner 12-04: every character picture goes through era_figure)."""
    from controller import outfit_render
    _, pid = players()
    _, other = players()
    with SessionLocal() as db:
        ids = outfit_render.global_maids(db, 4)["maids"]             # the layout needs 4
        MaidRepo(db).add(*[PlayerMaid(player_id=pid, maid_id=i, data={}) for i in ids])   # pid hires them (test setup)
        MaidRepo(db).commit()
    maids.extend(ids)
    lay = outfit_render.team_layouts()["layouts"][0]["code"]          # a real layout code
    r = client.post("/api/v1/admin/maids/team", json={"maid_ids": ids, "layout": lay, "player_id": str(other)}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]["code"]) == (404, "maid.not_found"), r.text
    for path in ("/api/v1/admin/maids/poses", "/api/v1/admin/maids/render"):   # removed routes
        assert client.post(path, json={}, headers=admin_h).status_code in (404, 405), path   # 405: only DELETE /maids/{id} matches


def test_level_up_logged(players, put_setting, maids):              # owner 12-04: 玩家等級 counts maid_level_up
    """A class that ended: her level in this player's game goes up AND one player_log maid_level_up {maid_id, from, to}."""
    from controller import maid_life                                 # the code under test
    from model.player import PlayerLog                               # the log row
    put_setting("level_stat_ranges", {"stats": {"strength": {"2": [1, 99]}}})   # test-only range
    put_setting("training_rules", {"levels": {"1": {"fee": 1, "hours": 1, "gain": {"strength": 5}}}})   # test-only gain
    _, pid = players()
    mid = "Tst" + uuid.uuid4().hex[:9].translate(str.maketrans("0123456789", "abcdefghij"))   # 12 letters, this test's
    maids.append(mid)
    with SessionLocal() as db:                                       # a hired maid whose Lv.1 -> 2 class just ended
        db.add(Maid(id=mid, data={"id": mid}))
        db.flush()
        db.add(PlayerMaid(player_id=pid, maid_id=mid, data={"level": 1, "stats": {"strength": 10}}, training_to=2, training_until=1))
        db.commit()
        pm = db.get(PlayerMaid, (pid, mid))
        maid_life._finish(db, pm); db.commit()
    with SessionLocal() as db:
        pm = db.get(PlayerMaid, (pid, mid))
        assert pm.data["level"] == 2 and pm.data["stats"]["strength"] == 15 and pm.training_to is None
        logs = db.scalars(select(PlayerLog).where(PlayerLog.player_id == pid, PlayerLog.kind == "maid_level_up")).all()
        assert [x.detail for x in logs] == [{"maid_id": mid, "from": 1, "to": 2}]   # one row
        maid_life._finish(db, pm)                                    # nothing left to finish: no second row
        assert db.scalars(select(PlayerLog).where(PlayerLog.player_id == pid, PlayerLog.kind == "maid_level_up")).all() == logs
