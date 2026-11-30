"""Players: profile, consents, login and behavior events (doc/proposal_events.md). Fake LINE; only this test's players."""
import json                                                          # X-Client header
import threading                                                     # concurrent first calls
import uuid                                                          # random ids

from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import select                                        # read rows back (tests may read the DB)

from core.database import SessionLocal                               # DB session for read-back
from main import api                                                 # the app
from model.player import Player, PlayerConsent, PlayerLog          # rows to read back

client = TestClient(api)                                             # one client for the module


def _events(pid, kind=None):                                         # this player's events, oldest first
    with SessionLocal() as db:                                       # short session
        q = select(PlayerLog).where(PlayerLog.player_id == pid).order_by(PlayerLog.at, PlayerLog.id)   # by time
        return db.scalars(q.where(PlayerLog.kind == kind) if kind else q).all()   # optional kind filter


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


def _list(admin_h, **params):                                        # GET /admin/players
    r = client.get("/api/v1/admin/players", params=params, headers=admin_h)
    assert r.status_code == 200, r.text
    return r.json()


def test_admin_players_search_by_name_part(players, admin_h):
    tag = f"搜尋{uuid.uuid4().hex[:8]}"                               # a name only this test uses
    _, a = players(f"{tag}甲")
    _, b = players(f"{tag}乙")
    body = _list(admin_h, q=tag)
    assert body["total"] == 2 and [p["id"] for p in body["players"]] == [str(b), str(a)]   # newest first
    assert set(body["players"][0]) == {"id", "display_name", "provider", "status", "joined_at", "last_seen_at"}
    assert body["players"][0]["provider"] == "line"


def test_admin_players_search_by_id_and_line_sub(players, admin_h):
    _, pid = players()
    with SessionLocal() as db:
        sub = db.get(Player, pid).line_user_id                       # its LINE sub
    assert [p["id"] for p in _list(admin_h, q=str(pid))["players"]] == [str(pid)]
    assert [p["id"] for p in _list(admin_h, q=sub)["players"]] == [str(pid)]


def test_admin_players_status_filter(players, admin_h):
    tag = f"狀態{uuid.uuid4().hex[:8]}"
    _, a = players(f"{tag}甲")
    _, b = players(f"{tag}乙")
    assert client.patch(f"/api/v1/admin/players/{a}", json={"status": "suspended"}, headers=admin_h).status_code == 200
    assert [p["id"] for p in _list(admin_h, q=tag, status="suspended")["players"]] == [str(a)]
    assert [p["id"] for p in _list(admin_h, q=tag, status="active")["players"]] == [str(b)]
    assert client.get("/api/v1/admin/players", params={"status": "gone"}, headers=admin_h).status_code == 422


def test_admin_players_paging_and_admin_only(players, admin_h):
    tag = f"分頁{uuid.uuid4().hex[:8]}"
    ids = [str(players(f"{tag}{i}")[1]) for i in range(3)][::-1]     # newest first
    pages = [_list(admin_h, q=tag, limit=2, offset=o) for o in (0, 2)]
    assert [p["total"] for p in pages] == [3, 3]
    assert [p["id"] for pg in pages for p in pg["players"]] == ids   # every one once, in order
    assert client.get("/api/v1/admin/players", params={"limit": 0}, headers=admin_h).status_code == 422
    assert client.get("/api/v1/admin/players").status_code in (401, 403)   # no admin credentials



def test_admin_creates_a_player_without_sign_in(admin_h):
    r = client.post("/api/v1/admin/players", json={"display_name": "測試超級玩家"}, headers=admin_h)   # no LINE / Facebook
    assert r.status_code == 200, r.text
    pid = uuid.UUID(r.json()["id"])                                  # the new player
    try:
        assert r.json()["status"] == "active" and r.json()["display_name"] == "測試超級玩家"
        rows = client.get("/api/v1/admin/players", params={"q": str(pid)}, headers=admin_h).json()["players"]
        assert [(x["id"], x["provider"]) for x in rows] == [(str(pid), None)]   # no sign-in account: provider null
        with SessionLocal() as db:
            p = db.get(Player, pid)                                  # read back from the DB
            assert p.line_user_id is None and p.facebook_user_id is None and p.status == "active"
        assert client.post("/api/v1/admin/players", json={"display_name": ""}, headers=admin_h).status_code == 422
        assert client.post("/api/v1/admin/players", json={"display_name": "x"}).status_code in (401, 403)   # admin only
    finally:
        with SessionLocal() as db:                                   # only the player this test made
            db.delete(db.get(Player, pid))
            db.commit()
