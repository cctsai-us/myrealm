"""Members, consents, login and behavior events (doc/proposal_events.md). Fake LINE; only this test's players."""
import json
import threading
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from core.database import SessionLocal
from main import api
from model.member import Member, MemberConsent, PlayerEvent

client = TestClient(api)


def _events(pid, kind=None):
    with SessionLocal() as db:
        q = select(PlayerEvent).where(PlayerEvent.player_id == pid).order_by(PlayerEvent.at, PlayerEvent.id)
        return db.scalars(q.where(PlayerEvent.kind == kind) if kind else q).all()


def test_one_login_per_token_even_concurrent(fake_line, players):
    h, pid = players("小明")                                         # first /me: one login
    users, _ = fake_line
    tok = f"tok-{uuid.uuid4()}"                                      # a new token of the same user
    users[tok] = dict(users[h["Authorization"][7:]])
    hh = {"Authorization": f"Bearer {tok}", "X-Client": json.dumps({"os": "ios", "lang": "zh-TW", "in_client": True,
                                                                    "ip": "1.2.3.4"})}
    out = []
    ts = [threading.Thread(target=lambda: out.append(client.get("/api/v1/me", headers=hh))) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert all(r.status_code == 200 for r in out) and len({r.json()["id"] for r in out}) == 1
    logins = _events(pid, "login")
    assert len(logins) == 2
    d = logins[1].detail
    assert d["line_name"] == "小明" and d["os"] == "ios" and d["in_client"] is True and "ip" not in d
    assert len(d["sub_tail"]) == 4
    with SessionLocal() as db:
        assert db.get(Member, pid).last_active_at >= logins[1].at


def test_behavior_events(players):
    h, pid = players()
    assert client.post("/api/v1/events", json={"events": []}).status_code == 401
    r = client.post("/api/v1/events", json={"events": [{"kind": "page_view", "detail": {"path": "/zh-TW"}}] * 51}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "events.too_many"
    r = client.post("/api/v1/events", json={"events": [{"kind": "x", "detail": {"t": "字" * 1500}}]}, headers=h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "events.detail_too_big"
    r = client.post("/api/v1/events", json={"events": [{"kind": "", "detail": {}}]}, headers=h)
    assert r.status_code == 400
    r = client.post("/api/v1/events", json={"events": [{"kind": "app_open"}, {"kind": "app_hide", "detail": {"s": 12}}]},
                    headers=h)
    assert r.json() == {"stored": 2}
    got = [(e.kind, e.detail) for e in _events(pid) if e.kind != "login"]
    assert got == [("app_open", {}), ("app_hide", {"s": 12})]


def test_member_profile_and_consents(players, admin_h):
    h, pid = players()
    m = client.get("/api/v1/member", headers=h).json()
    assert m["status"] == "active" and m["locale"] == "zh-TW" and m["notify_push"] is True and m["consents"] == {}
    r = client.patch("/api/v1/member", json={"locale": "ja", "notify_push": False, "quiet_from_min": 1320,
                                             "quiet_to_min": 420}, headers=h)
    assert r.status_code == 200 and r.json()["locale"] == "ja" and r.json()["quiet_from_min"] == 1320
    assert client.patch("/api/v1/member", json={"quiet_to_min": 1440}, headers=h).status_code == 400
    assert client.patch("/api/v1/member", json={"locale": "Bad Locale"}, headers=h).status_code == 400
    assert client.patch("/api/v1/member", json={"locale": None}, headers=h).status_code == 400
    assert client.patch("/api/v1/member", json={"status": "active"}, headers=h).json()["status"] == "active"   # ignored
    client.post("/api/v1/member/consents", json={"kind": "terms", "version": "2026-11", "granted": True}, headers=h)
    r = client.post("/api/v1/member/consents", json={"kind": "push", "version": "1", "granted": False}, headers=h)
    assert r.json()["consents"]["push"]["granted"] is False and r.json()["consents"]["terms"]["granted"] is True
    client.post("/api/v1/member/consents", json={"kind": "push", "version": "1", "granted": True}, headers=h)
    with SessionLocal() as db:                                       # history kept, latest wins
        rows = db.scalars(select(MemberConsent).where(MemberConsent.player_id == pid, MemberConsent.kind == "push")
                          .order_by(MemberConsent.at, MemberConsent.id)).all()
        assert [c.granted for c in rows] == [False, True]
        mm = db.get(Member, pid)
        assert (mm.locale, mm.notify_push, mm.quiet_to_min) == ("ja", False, 420)
    assert client.patch(f"/api/v1/admin/members/{pid}", json={"status": "gone"}, headers=admin_h).status_code == 400
    assert client.patch(f"/api/v1/admin/members/{uuid.uuid4()}", json={"status": "left"}, headers=admin_h).status_code == 404
    assert client.get(f"/api/v1/admin/members/{pid}", headers=admin_h).json()["consents"]["push"]["granted"] is True
