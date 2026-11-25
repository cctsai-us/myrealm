"""PBL: points ledger (append-only, idempotent, never negative), badges, leaderboards (live + snapshot).
Catalog rows use unique test keys and are removed afterwards; players are deleted (ledger rows cascade)."""
import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text
from sqlalchemy.exc import DBAPIError

from conftest import tkey
from core.database import SessionLocal
from helper import period
from main import api
from model.pbl import Badge, Leaderboard, PlayerBadge, PointKind, PointTxn

client = TestClient(api)


@pytest.fixture
def catalog(admin_h):
    """Unique point kind / badge / leaderboard keys made by this test, removed afterwards. Tests list it BEFORE
    `players`, so the players (and, by cascade, their ledger rows) are deleted first."""
    made = {"kinds": [], "badges": [], "boards": []}
    yield made
    with SessionLocal() as db:
        db.execute(delete(Leaderboard).where(Leaderboard.key.in_(made["boards"])))
        ids = select(Badge.id).where(Badge.key.in_(made["badges"]))
        db.execute(delete(PlayerBadge).where(PlayerBadge.badge_id.in_(ids)))
        db.execute(delete(Badge).where(Badge.key.in_(made["badges"])))
        db.execute(delete(PointKind).where(PointKind.key.in_(made["kinds"])))
        db.commit()


@pytest.fixture
def kind(admin_h, catalog):
    k = tkey("k")
    r = client.put(f"/api/v1/admin/point-kinds/{k}", json={"name": "測試資金", "sort": 1}, headers=admin_h)
    assert r.status_code == 200
    catalog["kinds"].append(k)
    return k


def _award(admin_h, pid, kind, delta, reason="測試", idem=None):
    return client.post("/api/v1/admin/points", json={"player_id": str(pid), "kind": kind, "delta": delta,
                                                     "reason": reason, "idem_key": idem}, headers=admin_h)


def test_points_ledger(kind, players, admin_h):
    h, pid = players()
    assert _award(admin_h, pid, kind, 10).json()["balance_after"] == 10
    r = _award(admin_h, pid, kind, 5, idem="daily-1")
    assert r.json()["balance_after"] == 15 and r.json()["duplicate"] is False
    r = _award(admin_h, pid, kind, 5, idem="daily-1")                # retry: stored once
    assert r.json()["balance_after"] == 15 and r.json()["duplicate"] is True
    r = _award(admin_h, pid, kind, -20)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "points.insufficient"
    assert _award(admin_h, pid, kind, -15).json()["balance_after"] == 0
    assert _award(admin_h, pid, kind, 0).status_code == 400
    assert _award(admin_h, pid, "nope_kind", 1).status_code == 404
    assert _award(admin_h, uuid.uuid4(), kind, 1).status_code == 404
    me = client.get("/api/v1/me/points", headers=h).json()
    assert {"kind": kind, "name": "測試資金", "balance": 0} in me["balances"]
    assert [t["delta"] for t in me["recent"]] == [-15, 5, 10]
    with SessionLocal() as db:                                       # read back ledger + view
        rows = db.scalars(select(PointTxn).where(PointTxn.player_id == pid).order_by(PointTxn.at, PointTxn.id)).all()
        assert [(t.delta, t.balance_after) for t in rows] == [(10, 10), (5, 15), (-15, 0)]
        bal = db.execute(text("SELECT balance, txns FROM game.point_balance WHERE player_id = :p AND kind = :k"),
                         {"p": pid, "k": kind}).one()
        assert tuple(bal) == (0, 3)
        tid = rows[0].id
    for sql in ("UPDATE game.point_txn SET delta = 99 WHERE id = :i", "DELETE FROM game.point_txn WHERE id = :i"):
        with SessionLocal() as db, pytest.raises(DBAPIError, match="append-only"):
            db.execute(text(sql), {"i": tid})


def test_concurrent_awards_keep_exact_balance(kind, players, admin_h):
    _, pid = players()
    out = []
    ts = [threading.Thread(target=lambda: out.append(_award(admin_h, pid, kind, 1))) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(r.json()["balance_after"] for r in out) == list(range(1, 9))


def test_ledger_deleted_with_player(kind, admin_h, fake_line):
    from model.player import Player
    users, _ = fake_line
    sub, tok = f"test-{uuid.uuid4()}", f"tok-{uuid.uuid4()}"
    users[tok] = {"sub": sub, "name": "x"}
    pid = uuid.UUID(client.get("/api/v1/me", headers={"Authorization": f"Bearer {tok}"}).json()["id"])
    _award(admin_h, pid, kind, 3)
    with SessionLocal() as db:
        db.execute(delete(Player).where(Player.id == pid))           # cascade is allowed
        db.commit()
        assert db.scalars(select(PointTxn).where(PointTxn.player_id == pid)).first() is None


def test_badges(catalog, players, admin_h):
    h, pid = players()
    b = tkey("b")
    catalog["badges"].append(b)
    assert client.put(f"/api/v1/admin/badges/{b}", json={"name": "主從契約"}).status_code == 401
    r = client.put(f"/api/v1/admin/badges/{b}", json={"name": "主從契約", "description": "選好女僕"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["active"] is True
    assert client.put("/api/v1/admin/badges/Bad-Key", json={"name": "x"}, headers=admin_h).status_code == 400
    mine = {x["key"]: x for x in client.get("/api/v1/me/badges", headers=h).json()["badges"]}
    assert mine[b]["earned"] is False
    r = client.post(f"/api/v1/admin/badges/{b}/award", json={"player_id": str(pid), "reason": "測試"}, headers=admin_h)
    assert r.json() == {"key": b, "new": True}
    r = client.post(f"/api/v1/admin/badges/{b}/award", json={"player_id": str(pid)}, headers=admin_h)
    assert r.json() == {"key": b, "new": False}
    mine = {x["key"]: x for x in client.get("/api/v1/me/badges", headers=h).json()["badges"]}
    assert mine[b]["earned"] is True and mine[b]["earned_at"]
    with SessionLocal() as db:
        bid = db.scalars(select(Badge.id).where(Badge.key == b)).one()
        pb = db.get(PlayerBadge, (pid, bid))
        assert pb.awarded_by == "admin" and pb.reason == "測試"
    r = client.delete(f"/api/v1/admin/badges/{b}", headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "badge.in_use"
    assert client.delete(f"/api/v1/admin/players/{pid}/badges/{b}", headers=admin_h).status_code == 200
    assert client.delete(f"/api/v1/admin/badges/{b}", headers=admin_h).status_code == 200


def test_leaderboard(kind, catalog, players, admin_h):
    lb = tkey("lb")
    catalog["boards"].append(lb)
    base = {"name": "家門聲望榜", "point_kind": kind, "periods": ["weekly", "all_time"], "tz": "Asia/Taipei", "size": 2}
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "periods": ["daily"]}, headers=admin_h).status_code == 400
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "tz": "Mars/Base"}, headers=admin_h).status_code == 400
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json={**base, "point_kind": "nope"}, headers=admin_h).status_code == 400
    assert client.put(f"/api/v1/admin/leaderboards/{lb}", json=base, headers=admin_h).status_code == 200

    (h1, p1), (h2, p2), (h3, p3) = players(), players(), players()
    for h in (h1, h2, h3):
        client.get("/api/v1/mansion", headers=h)                     # public name = mansion full name
    _award(admin_h, p1, kind, 30)
    _award(admin_h, p2, kind, 50)
    _award(admin_h, p3, kind, 40)
    _award(admin_h, p2, kind, -45)                                   # spending does not lower the rank

    r = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly"}, headers=h1)
    assert r.status_code == 200
    body = r.json()
    assert [(x["rank"], x["score"]) for x in body["rows"]] == [(1, 50), (2, 40)]          # size 2
    assert body["me"] == {"rank": 3, "score": 30} and not any(x["is_me"] for x in body["rows"])
    assert all(x["mansion_name"] for x in body["rows"]) and "player_id" not in body["rows"][0]
    assert body["period_key"] == period.window("weekly", "Asia/Taipei")[0] and body["frozen"] is False
    assert client.get(f"/api/v1/leaderboards/{lb}", params={"period": "monthly"}, headers=h1).status_code == 404
    assert client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly", "period_key": "x"}, headers=h1).status_code == 400
    assert lb in [x["key"] for x in client.get("/api/v1/leaderboards", headers=h1).json()["leaderboards"]]

    r = client.patch(f"/api/v1/admin/members/{p2}", json={"status": "suspended"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "suspended"
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "all_time"}, headers=h1).json()
    assert [(x["rank"], x["score"], x["is_me"]) for x in body["rows"]] == [(1, 40, False), (2, 30, True)]

    r = client.post(f"/api/v1/admin/leaderboards/{lb}/snapshots", json={"period": "weekly"}, headers=admin_h)
    assert r.status_code == 200 and [x["score"] for x in r.json()["rows"]] == [40, 30]
    _award(admin_h, p1, kind, 100)                                   # after the freeze
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "weekly"}, headers=h1).json()
    assert body["frozen"] is True and [x["score"] for x in body["rows"]] == [40, 30] and body["me"]["rank"] == 2
    body = client.get(f"/api/v1/leaderboards/{lb}", params={"period": "all_time"}, headers=h1).json()
    assert body["rows"][0] == {"rank": 1, "score": 130, "mansion_name": body["rows"][0]["mansion_name"], "is_me": True}


def test_periods():
    k, s, e = period.window("weekly", "Asia/Taipei", at_ms=1795276800000)        # 2026-11-22 00:00 Taipei (Sunday)
    assert k == "2026-W47" and e - s == 7 * 86400000
    assert period.window("weekly", "Asia/Taipei", key="2026-W47") == (k, s, e)
    k, s, e = period.window("monthly", "Asia/Taipei", key="2026-12")
    assert k == "2026-12" and (e - s) == 31 * 86400000
    assert period.window("all_time", "Asia/Taipei")[0] == "all"
    with pytest.raises(ValueError):
        period.window("monthly", "Asia/Taipei", key="2026-13")
