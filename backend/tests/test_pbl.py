"""PBL: points ledger (append-only, idempotent, never negative), badges, leaderboards (live + snapshot).
Catalog rows use unique test keys and are removed afterwards; players are deleted (ledger rows cascade)."""
import threading                                                     # concurrent awards
import uuid                                                          # random ids

import pytest                                                        # fixtures, raises
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete, select, text                          # cleanup, read back
from sqlalchemy.exc import DBAPIError                                # DB refusals

from conftest import tkey                                            # unique catalog keys
from core.database import SessionLocal                               # DB session for read-back
from helper import period                                            # leaderboard windows
from main import api                                                 # the app
from model.pbl import Badge, Leaderboard, PlayerBadge, PointKind, PointTxn   # rows to read / clean

client = TestClient(api)                                             # one client for the module


@pytest.fixture
def catalog(admin_h):                                                # catalog rows this test made
    """Unique point kind / badge / leaderboard keys made by this test, removed afterwards. Tests list it BEFORE
    `players`, so the players (and, by cascade, their ledger rows) are deleted first."""
    made = {"kinds": [], "badges": [], "boards": []}                 # filled by the test
    yield made                                                       # the test appends keys
    with SessionLocal() as db:                                       # cleanup, only ours
        db.execute(delete(Leaderboard).where(Leaderboard.key.in_(made["boards"])))   # boards
        ids = select(Badge.id).where(Badge.key.in_(made["badges"]))  # our badge ids
        db.execute(delete(PlayerBadge).where(PlayerBadge.badge_id.in_(ids)))   # awards first
        db.execute(delete(Badge).where(Badge.key.in_(made["badges"])))   # then badges
        db.execute(delete(PointKind).where(PointKind.key.in_(made["kinds"])))   # point kinds
        db.commit()                                                  # done


@pytest.fixture
def kind(admin_h, catalog):                                          # one test point kind
    k = tkey("k")                                                    # unique key
    r = client.put(f"/api/v1/admin/point-kinds/{k}", json={"name": "測試資金", "sort": 1}, headers=admin_h)   # create
    assert r.status_code == 200                                      # created
    catalog["kinds"].append(k)                                       # cleanup
    return k                                                         # the key


def _award(admin_h, pid, kind, delta, reason="測試", idem=None):     # POST /admin/points
    return client.post("/api/v1/admin/points", json={"player_id": str(pid), "kind": kind, "delta": delta,
                                                     "reason": reason, "idem_key": idem}, headers=admin_h)   # response


def test_points_ledger(kind, players, admin_h):                      # balance math, idempotency, no negatives
    h, pid = players()                                               # one player
    assert _award(admin_h, pid, kind, 10).json()["balance_after"] == 10   # +10
    r = _award(admin_h, pid, kind, 5, idem="daily-1")                # +5 with a key
    assert r.json()["balance_after"] == 15 and r.json()["duplicate"] is False   # stored
    r = _award(admin_h, pid, kind, 5, idem="daily-1")                # retry: stored once
    assert r.json()["balance_after"] == 15 and r.json()["duplicate"] is True   # not twice
    r = _award(admin_h, pid, kind, -20)                              # more than she has
    assert r.status_code == 409 and r.json()["detail"]["code"] == "points.insufficient"   # refused
    assert _award(admin_h, pid, kind, -15).json()["balance_after"] == 0   # exactly all
    assert _award(admin_h, pid, kind, 0).status_code == 400          # zero refused
    assert _award(admin_h, pid, "nope_kind", 1).status_code == 404   # unknown kind
    assert _award(admin_h, uuid.uuid4(), kind, 1).status_code == 404   # unknown player
    me = client.get("/api/v1/player/points", headers=h).json()       # was /api/v1/me/points
    assert {"kind": kind, "name": "測試資金", "balance": 0} in me["balances"]   # balance shown
    assert [t["delta"] for t in me["recent"]] == [-15, 5, 10]        # newest first
    with SessionLocal() as db:                                       # read back ledger + view
        rows = db.scalars(select(PointTxn).where(PointTxn.player_id == pid).order_by(PointTxn.at, PointTxn.id)).all()   # ledger
        assert [(t.delta, t.balance_after) for t in rows] == [(10, 10), (5, 15), (-15, 0)]   # three rows
        bal = db.execute(text("SELECT balance, txns FROM game.point_balance WHERE player_id = :p AND kind = :k"),
                         {"p": pid, "k": kind}).one()                # the balance view
        assert tuple(bal) == (0, 3)                                  # matches
        tid = rows[0].id                                             # one ledger row
    for sql in ("UPDATE game.point_txn SET delta = 99 WHERE id = :i", "DELETE FROM game.point_txn WHERE id = :i"):   # tamper
        with SessionLocal() as db, pytest.raises(DBAPIError, match="append-only"):   # the DB refuses
            db.execute(text(sql), {"i": tid})                        # try it


def test_concurrent_awards_keep_exact_balance(kind, players, admin_h):   # 8 awards at once
    _, pid = players()                                               # one player
    out = []                                                         # responses
    ts = [threading.Thread(target=lambda: out.append(_award(admin_h, pid, kind, 1))) for _ in range(8)]   # +1 each
    [t.start() for t in ts]                                          # go
    [t.join() for t in ts]                                           # wait
    assert sorted(r.json()["balance_after"] for r in out) == list(range(1, 9))   # 1..8, none lost


def test_ledger_deleted_with_player(kind, admin_h, fake_line):       # deleting a player takes the ledger
    from model.player import Player                                  # the row to delete
    users, _ = fake_line                                             # fake LINE
    sub, tok = f"test-{uuid.uuid4()}", f"tok-{uuid.uuid4()}"         # a new LINE user
    users[tok] = {"sub": sub, "name": "x"}                           # LINE knows the token
    pid = uuid.UUID(client.get("/api/v1/player", headers={"Authorization": f"Bearer {tok}"}).json()["id"])   # was /api/v1/me
    _award(admin_h, pid, kind, 3)                                    # one ledger row
    with SessionLocal() as db:                                       # delete directly
        db.execute(delete(Player).where(Player.id == pid))           # cascade is allowed
        db.commit()                                                  # done
        assert db.scalars(select(PointTxn).where(PointTxn.player_id == pid)).first() is None   # ledger gone


def test_badges(catalog, players, admin_h):                          # catalog, award, revoke
    h, pid = players()                                               # one player
    b = tkey("b")                                                    # unique badge key
    catalog["badges"].append(b)                                      # cleanup
    assert client.put(f"/api/v1/admin/badges/{b}", json={"name": "主從契約"}).status_code == 401   # no admin key
    r = client.put(f"/api/v1/admin/badges/{b}", json={"name": "主從契約", "description": "選好女僕"}, headers=admin_h)   # create
    assert r.status_code == 200 and r.json()["active"] is True      # active by default
    assert client.put("/api/v1/admin/badges/Bad-Key", json={"name": "x"}, headers=admin_h).status_code == 400   # bad key
    mine = {x["key"]: x for x in client.get("/api/v1/player/badges", headers=h).json()["badges"]}   # was /me/badges
    assert mine[b]["earned"] is False                                # not yet
    r = client.post(f"/api/v1/admin/badges/{b}/award", json={"player_id": str(pid), "reason": "測試"}, headers=admin_h)   # give
    assert r.json() == {"key": b, "new": True}                       # new award
    r = client.post(f"/api/v1/admin/badges/{b}/award", json={"player_id": str(pid)}, headers=admin_h)   # again
    assert r.json() == {"key": b, "new": False}                      # idempotent
    mine = {x["key"]: x for x in client.get("/api/v1/player/badges", headers=h).json()["badges"]}   # was /me/badges
    assert mine[b]["earned"] is True and mine[b]["earned_at"]        # earned now
    with SessionLocal() as db:                                       # read back
        bid = db.scalars(select(Badge.id).where(Badge.key == b)).one()   # badge id
        pb = db.get(PlayerBadge, (pid, bid))                         # the award row
        assert pb.awarded_by == "admin" and pb.reason == "測試"      # who and why
    r = client.delete(f"/api/v1/admin/badges/{b}", headers=admin_h)  # delete while awarded
    assert r.status_code == 409 and r.json()["detail"]["code"] == "badge.in_use"   # refused
    assert client.delete(f"/api/v1/admin/players/{pid}/badges/{b}", headers=admin_h).status_code == 200   # revoke
    assert client.delete(f"/api/v1/admin/badges/{b}", headers=admin_h).status_code == 200   # now deletable


def test_leaderboard(kind, catalog, players, admin_h):               # live ranking, suspended players, snapshots
    lb = tkey("lb")                                                  # unique board key
    catalog["boards"].append(lb)                                     # cleanup
    base = {"name": "家門聲望榜", "point_kind": kind, "periods": ["weekly", "all_time"], "tz": "Asia/Taipei", "size": 2}   # board
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "periods": ["daily"]}, headers=admin_h).status_code == 400   # bad period
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "tz": "Mars/Base"}, headers=admin_h).status_code == 400   # bad zone
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "point_kind": "nope"}, headers=admin_h).status_code == 400   # bad kind
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json=base, headers=admin_h).status_code == 200   # created

    (h1, p1), (h2, p2), (h3, p3) = players(), players(), players()   # three players
    for h in (h1, h2, h3):                                           # each needs a mansion
        client.get("/api/v1/mansion", headers=h)                     # public name = mansion full name
    _award(admin_h, p1, kind, 30)                                    # p1 30
    _award(admin_h, p2, kind, 50)                                    # p2 50
    _award(admin_h, p3, kind, 40)                                    # p3 40
    _award(admin_h, p2, kind, -45)                                   # spending does not lower the rank

    r = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly"}, headers=h1)   # p1 looks
    assert r.status_code == 200                                      # ok
    body = r.json()                                                  # the ranking
    assert [(x["rank"], x["score"]) for x in body["rows"]] == [(1, 50), (2, 40)]          # size 2
    assert body["me"] == {"rank": 3, "score": 30} and not any(x["is_me"] for x in body["rows"])   # me below the top
    assert all(x["mansion_name"] for x in body["rows"]) and "player_id" not in body["rows"][0]   # no ids leak
    assert body["period_key"] == period.window("weekly", "Asia/Taipei")[0] and body["frozen"] is False   # this week, live
    assert client.get(f"/api/v1/leaderboards/{lb}", params={"period": "monthly"}, headers=h1).status_code == 404   # not offered
    assert client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly", "period_key": "x"}, headers=h1).status_code == 400   # bad key
    assert lb in [x["key"] for x in client.get("/api/v1/leaderboards", headers=h1).json()["leaderboards"]]   # listed

    r = client.patch(f"/api/v1/admin/players/{p2}", json={"status": "suspended"}, headers=admin_h)   # was /admin/members
    assert r.status_code == 200 and r.json()["status"] == "suspended"   # suspended
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "all_time"}, headers=h1).json()   # again
    assert [(x["rank"], x["score"], x["is_me"]) for x in body["rows"]] == [(1, 40, False), (2, 30, True)]   # p2 gone

    r = client.post(f"/api/v1/admin/leaderboards/{lb}/snapshots", json={"period": "weekly"}, headers=admin_h)   # freeze
    assert r.status_code == 200 and [x["score"] for x in r.json()["rows"]] == [40, 30]   # frozen rows
    _award(admin_h, p1, kind, 100)                                   # after the freeze
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly"}, headers=h1).json()   # weekly
    assert body["frozen"] is True and [x["score"] for x in body["rows"]] == [40, 30] and body["me"]["rank"] == 2   # unchanged
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "all_time"}, headers=h1).json()   # all time is live
    assert body["rows"][0] == {"rank": 1, "score": 130, "mansion_name": body["rows"][0]["mansion_name"], "is_me": True}   # p1 first


def test_periods():                                                  # window math
    k, s, e = period.window("weekly", "Asia/Taipei", at_ms=1795276800000)        # 2026-11-22 00:00 Taipei (Sunday)
    assert k == "2026-W47" and e - s == 7 * 86400000                 # ISO week, 7 days
    assert period.window("weekly", "Asia/Taipei", key="2026-W47") == (k, s, e)   # by key = same
    k, s, e = period.window("monthly", "Asia/Taipei", key="2026-12")  # December
    assert k == "2026-12" and (e - s) == 31 * 86400000               # 31 days
    assert period.window("all_time", "Asia/Taipei")[0] == "all"      # one window
    with pytest.raises(ValueError):                                  # bad month
        period.window("monthly", "Asia/Taipei", key="2026-13")       # refused
