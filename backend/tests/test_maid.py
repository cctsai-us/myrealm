"""Maids after the key change (owner 12-04, 0055): game.maid.id = her 12-letter maid_id; each player's version of her
= game.player_maid, key (player_id, maid_id). Admin word list and pool; maids not in any era; ownership checks;
level up. Touches only rows it created (players by id, maids by their ids, words by their unique test keys);
global/maids.json is copied to tmp_path, never written."""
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

def test_team_needs_angle_pictures(global_tmp, maids, admin_h, monkeypatch):
    """Owner 12-04: a team picture can hold any characters, no player check; each needs an approved front + both 45
    set. 4 new maids have none: 409 team.no_pose_picture, and nothing reaches the queue."""
    from controller import outfit_render
    monkeypatch.setattr(outfit_render, "_push", lambda *a, **k: pytest.fail("queued"))   # never the real queue
    with SessionLocal() as db:
        ids = outfit_render.global_maids(db, 4)["maids"]             # the layout needs 4
    maids.extend(ids)
    lay = outfit_render.team_layouts()["layouts"][0]["code"]          # a real layout code
    r = client.post("/api/v1/admin/maids/team", json={"ids": ids, "sets": ["stand"] * 4, "layout": lay}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]["code"]) == (409, "team.no_pose_picture"), r.text


def test_class_adds_points_no_level_up(players, put_setting, maids):   # owner 12-05
    """A class is for one stat: fee / hours / points by the formulas of Lv; no level up; max_per_level classes per stat
    per level; each class kept in data.training[Lv][stat] with its points and time, and in her history."""
    from controller import maid_life, pbl                            # the code under test, the wallet
    from helper.errors import AppError
    from model.maid_log import MaidLogRepo
    from model.player import PlayerRepo
    put_setting("training_rules", {"fee": "Lv * 30000", "hours": "Lv * 1.5", "gain": "int(5 * random(2, 6) / Lv)",
                                   "max_per_level": {"1": 1, "2": 1, "3": 2, "4": 3, "5": 3}, "gems_per_hour": 1})
    _, pid = players()
    mid = "Tst" + uuid.uuid4().hex[:9].translate(str.maketrans("0123456789", "abcdefghij"))   # 12 letters, this test's
    maids.append(mid)
    with SessionLocal() as db:
        db.add(Maid(id=mid, data={"id": mid})); db.flush()
        db.add(PlayerMaid(player_id=pid, maid_id=mid, data={"level": 3, "stats": {"strength": 10, "intelligence": 10, "endurance": 10}}, hired_at=1))
        db.commit()
        pbl.award_many(db, pid, [("coin", 1_000_000, "test_seed", f"t:{uuid.uuid4()}"), ("gem", 100, "test_seed", f"t:{uuid.uuid4()}")])
        p = PlayerRepo(db).get(pid)
        with pytest.raises(AppError):
            maid_life.train(db, p, mid, "stamina")                   # not one of the three
        c0 = pbl.balance(db, pid, "coin")
        maid_life.train(db, p, mid, "intelligence")                  # Lv.3: 90000, 4.5 h
        assert c0 - pbl.balance(db, pid, "coin") == 90000
        maid_life.train_skip(db, p, mid)                             # 5 started hours x 1 gem; ends now
        pm = db.get(PlayerMaid, (pid, mid)); db.refresh(pm)
        one = pm.data["training"]["3"]["intelligence"][0]
        assert pm.data["level"] == 3 and pm.training_to is None and one["points"] in (3, 5, 6, 8, 10)   # int(5 x 2..6 / 3)
        assert pm.data["stats"]["intelligence"] == 10 + one["points"] and pm.data["stats"]["strength"] == 10 and one["done_at"]
        maid_life.train(db, p, mid, "intelligence"); maid_life.train_skip(db, p, mid)   # the 2nd and last Lv.3 class of this stat
        with pytest.raises(AppError) as e:
            maid_life.train(db, p, mid, "intelligence")
        assert e.value.code == "maid.train_limit"
        maid_life.train(db, p, mid, "strength")                      # another stat: its own count
        kinds = [x.kind for x in MaidLogRepo(db).list(pid, mid, None, None, 20)]
        assert kinds.count("class_start") == 3 and kinds.count("class_done") == 2 and kinds.count("class_skip") == 2


def test_training_table_matches_owner_numbers(put_setting):          # owner 12-05: the page's results
    from controller import maid_life
    t = maid_life.training_table(SessionLocal(), {"fee": "Lv * 30000", "hours": "Lv * 1.5", "gain": "int(5 * random(2, 6) / Lv)",
                                                  "max_per_level": {"1": 1, "2": 1, "3": 2, "4": 3, "5": 3}})
    assert t["rows"][0]["gains"] == [10, 15, 20, 25, 30] and t["rows"][2]["gains"] == [3, 5, 6, 8, 10]
    assert t["total"] == {"fee": 1080000, "hours": 54, "min": 33, "max": 104, "avg": 68.4, "n": 10} and t["all"]["fee"] == 3240000
