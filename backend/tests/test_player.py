"""Players: profile, consents, login and behavior events (doc/proposal_events.md). Fake LINE; only this test's players."""
import json                                                          # X-Client header
import threading                                                     # concurrent first calls
import uuid                                                          # random ids

from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import select                                        # read rows back (tests may read the DB)

from core.database import SessionLocal                               # DB session for read-back
from main import api                                                 # the app
from model.player import Player, PlayerConsent, PlayerEvent          # rows to read back

client = TestClient(api)                                             # one client for the module


def _events(pid, kind=None):                                         # this player's events, oldest first
    with SessionLocal() as db:                                       # short session
        q = select(PlayerEvent).where(PlayerEvent.player_id == pid).order_by(PlayerEvent.at, PlayerEvent.id)   # by time
        return db.scalars(q.where(PlayerEvent.kind == kind) if kind else q).all()   # optional kind filter


def test_one_login_per_token_even_concurrent(fake_line, players):    # 5 calls with one new token = 1 login
    h, pid = players("小明")                                         # first /player: one login
    users, _ = fake_line                                             # the fake LINE's token table
    tok = f"tok-{uuid.uuid4()}"                                      # a new token of the same user
    users[tok] = dict(users[h["Authorization"][7:]])                 # same LINE user
    hh = {"Authorization": f"Bearer {tok}", "X-Client": json.dumps({"os": "ios", "lang": "zh-TW", "in_client": True,
                                                                    "ip": "1.2.3.4"})}   # ip must be dropped
    out = []                                                         # responses
    ts = [threading.Thread(target=lambda: out.append(client.get("/api/v1/player", headers=hh))) for _ in range(5)]   # at once
    [t.start() for t in ts]                                          # go
    [t.join() for t in ts]                                           # wait
    assert all(r.status_code == 200 for r in out) and len({r.json()["id"] for r in out}) == 1   # same player
    logins = _events(pid, "login")                                   # login events
    assert len(logins) == 2                                          # first token + this one, not 6
    d = logins[1].detail                                             # the new login's facts
    assert d["line_name"] == "小明" and d["os"] == "ios" and d["in_client"] is True and "ip" not in d   # known keys only
    assert len(d["sub_tail"]) == 4                                   # never the whole LINE id
    with SessionLocal() as db:                                       # read back
        assert db.get(Player, pid).last_active_at >= logins[1].at    # was member.last_active_at


def test_behavior_events(players):                                   # POST /player/events limits and storage
    h, pid = players()                                               # one player
    assert client.post("/api/v1/player/events", json={"events": []}).status_code == 401   # no token
    r = client.post("/api/v1/player/events", json={"events": [{"kind": "page_view", "detail": {"path": "/zh-TW"}}] * 51}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "events.too_many"   # over 50
    r = client.post("/api/v1/player/events", json={"events": [{"kind": "x", "detail": {"t": "字" * 1500}}]}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "events.detail_too_big"   # over 4 KB
    r = client.post("/api/v1/player/events", json={"events": [{"kind": "", "detail": {}}]}, headers=h)
    assert r.status_code == 400                                      # empty kind
    r = client.post("/api/v1/player/events", json={"events": [{"kind": "app_open"}, {"kind": "app_hide", "detail": {"s": 12}}]},
                    headers=h)                                       # two good ones
    assert r.json() == {"stored": 2}                                 # both stored
    got = [(e.kind, e.detail) for e in _events(pid) if e.kind != "login"]   # read back
    assert got == [("app_open", {}), ("app_hide", {"s": 12})]        # in order


def test_player_profile_and_consents(players, admin_h):              # GET/PATCH /player, consents, admin status
    h, pid = players()                                               # one player
    m = client.get("/api/v1/player", headers=h).json()               # defaults
    assert m["status"] == "active" and m["locale"] == "zh-TW" and m["notify_push"] is True and m["consents"] == {}
    r = client.patch("/api/v1/player", json={"locale": "ja", "notify_push": False, "quiet_from_min": 1320,
                                             "quiet_to_min": 420}, headers=h)   # change preferences
    assert r.status_code == 200 and r.json()["locale"] == "ja" and r.json()["quiet_from_min"] == 1320
    assert client.patch("/api/v1/player", json={"quiet_to_min": 1440}, headers=h).status_code == 400   # out of range
    assert client.patch("/api/v1/player", json={"locale": "Bad Locale"}, headers=h).status_code == 400   # bad format
    assert client.patch("/api/v1/player", json={"locale": None}, headers=h).status_code == 400   # null
    assert client.patch("/api/v1/player", json={"status": "suspended"}, headers=h).json()["status"] == "active"   # ignored
    client.post("/api/v1/player/consents", json={"kind": "terms", "version": "2026-11", "granted": True}, headers=h)
    r = client.post("/api/v1/player/consents", json={"kind": "push", "version": "1", "granted": False}, headers=h)
    assert r.json()["consents"]["push"]["granted"] is False and r.json()["consents"]["terms"]["granted"] is True
    client.post("/api/v1/player/consents", json={"kind": "push", "version": "1", "granted": True}, headers=h)   # changed mind
    with SessionLocal() as db:                                       # history kept, latest wins
        rows = db.scalars(select(PlayerConsent).where(PlayerConsent.player_id == pid, PlayerConsent.kind == "push")
                          .order_by(PlayerConsent.at, PlayerConsent.id)).all()   # both rows
        assert [c.granted for c in rows] == [False, True]            # in order
        pp = db.get(Player, pid)                                     # read back
        assert (pp.locale, pp.notify_push, pp.quiet_to_min) == ("ja", False, 420)   # saved on player
    assert client.patch(f"/api/v1/admin/players/{pid}", json={"status": "gone"}, headers=admin_h).status_code == 400
    assert client.patch(f"/api/v1/admin/players/{uuid.uuid4()}", json={"status": "left"}, headers=admin_h).status_code == 404
    assert client.get(f"/api/v1/admin/players/{pid}", headers=admin_h).json()["consents"]["push"]["granted"] is True
