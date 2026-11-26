"""GET /api/v1/player (sign-in), /api/v1/liff/config and /health with a fake LINE. Touches only players it created."""
import uuid                                                          # unique test ids

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # in-process HTTP calls
from sqlalchemy import delete, select                                # cleanup, read back

from core.database import SessionLocal                               # read back from the DB
from main import api                                                 # the app
from model.player import Player                                      # rows to read / delete

client = TestClient(api)                                             # one client for the module


@pytest.fixture
def made():                                                          # LINE subs this test made
    """Line user ids created by a test; their players are deleted afterwards."""
    subs: list[str] = []                                             # filled by the test
    yield subs                                                       # the test appends
    with SessionLocal() as db:                                       # cleanup
        db.execute(delete(Player).where(Player.line_user_id.in_(subs)))   # only ours
        db.commit()                                                  # done


def _row(sub: str) -> Player | None:                                 # the player row of a LINE sub
    with SessionLocal() as db:                                       # short session
        return db.scalars(select(Player).where(Player.line_user_id == sub)).first()   # None if missing


def test_health():                                                   # deploy probe
    r = client.get("/health")                                        # no auth
    assert r.status_code == 200 and r.json() == {"status": "healthy"}   # always


def test_liff_config(monkeypatch):                                   # LIFF id for the page
    monkeypatch.setenv("LINE_LIFF_ID", "test-liff-id")               # test value
    r = client.get("/api/v1/liff/config")                            # public
    assert r.status_code == 200 and r.json() == {"liff_id": "test-liff-id"}   # as set


def test_no_token(fake_line):                                        # no Authorization header
    _, calls = fake_line                                             # what LINE was asked
    r = client.get("/api/v1/player")                                 # was /api/v1/me
    assert r.status_code == 401                                      # refused
    assert r.json()["detail"]["code"] == "auth.no_token"             # this reason
    assert calls == []                                               # LINE not asked without a token


def test_bad_token(fake_line):                                       # a token LINE refuses
    r = client.get("/api/v1/player", headers={"Authorization": f"Bearer bad-{uuid.uuid4()}"})   # unknown token
    assert r.status_code == 401                                      # refused
    assert r.json()["detail"] == {"code": "auth.line", "message": "LINE: Invalid IdToken."}   # LINE's reason


def test_first_call_creates_then_updates(fake_line, made):           # sign-in creates, later sign-ins refresh
    users, calls = fake_line                                         # fake LINE
    sub = f"test-{uuid.uuid4()}"                                     # a new LINE user
    made.append(sub)                                                 # cleanup
    t1 = f"tok-{uuid.uuid4()}"                                       # first token
    users[t1] = {"sub": sub, "name": "小明"}                          # LINE knows it

    r = client.get("/api/v1/player", headers={"Authorization": f"Bearer {t1}"})   # first call
    assert r.status_code == 200                                      # signed in
    body = r.json()                                                  # the player
    assert body["display_name"] == "小明"                            # LINE name
    first = _row(sub)                                                # read back from the DB
    assert first is not None and str(first.id) == body["id"]         # same row
    assert first.created_at == body["created_at"] and first.last_seen_at is not None   # times set

    t2 = f"tok-{uuid.uuid4()}"                                       # a new token: LINE is asked again
    users[t2] = {"sub": sub, "name": "小明明"}                        # name changed on LINE
    r = client.get("/api/v1/player", headers={"Authorization": f"Bearer {t2}"})   # second sign-in
    assert r.status_code == 200 and r.json()["id"] == body["id"]     # same player, not a new one
    second = _row(sub)                                               # read back
    assert second.display_name == "小明明"                           # name refreshed
    assert second.last_seen_at >= first.last_seen_at                 # later
    assert second.updated_at >= first.updated_at                     # later
    assert second.created_at == first.created_at                     # unchanged

    r = client.get("/api/v1/player", headers={"Authorization": f"Bearer {t2}"})   # same token again: cached
    assert r.status_code == 200                                      # still fine
    assert calls == [t1, t2]                                         # LINE asked once per token
