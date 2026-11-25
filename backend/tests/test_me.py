"""GET /api/v1/me, /api/v1/liff/config and /health with a fake LINE. Touches only players it created (by id)."""
import uuid                                                          # unique test ids

import pytest
from fastapi.testclient import TestClient                            # in-process HTTP calls
from sqlalchemy import delete, select

from core.database import SessionLocal                               # read back from the DB
from main import api
from model.player import Player

client = TestClient(api)


@pytest.fixture
def made():
    """Line user ids created by a test; their players are deleted afterwards."""
    subs: list[str] = []
    yield subs
    with SessionLocal() as db:
        db.execute(delete(Player).where(Player.line_user_id.in_(subs)))
        db.commit()


def _row(sub: str) -> Player | None:
    with SessionLocal() as db:
        return db.scalars(select(Player).where(Player.line_user_id == sub)).first()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "healthy"}


def test_liff_config(monkeypatch):
    monkeypatch.setenv("LINE_LIFF_ID", "test-liff-id")
    r = client.get("/api/v1/liff/config")
    assert r.status_code == 200 and r.json() == {"liff_id": "test-liff-id"}


def test_no_token(fake_line):
    _, calls = fake_line
    r = client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "auth.no_token"
    assert calls == []                                               # LINE not asked without a token


def test_bad_token(fake_line):
    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer bad-{uuid.uuid4()}"})
    assert r.status_code == 401
    assert r.json()["detail"] == {"code": "auth.line", "message": "LINE: Invalid IdToken."}


def test_first_call_creates_then_updates(fake_line, made):
    users, calls = fake_line
    sub = f"test-{uuid.uuid4()}"
    made.append(sub)
    t1 = f"tok-{uuid.uuid4()}"
    users[t1] = {"sub": sub, "name": "小明"}

    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {t1}"})
    assert r.status_code == 200
    body = r.json()
    assert body["display_name"] == "小明"
    first = _row(sub)                                                # read back from the DB
    assert first is not None and str(first.id) == body["id"]
    assert first.created_at == body["created_at"] and first.last_seen_at is not None

    t2 = f"tok-{uuid.uuid4()}"                                       # a new token: LINE is asked again
    users[t2] = {"sub": sub, "name": "小明明"}
    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {t2}"})
    assert r.status_code == 200 and r.json()["id"] == body["id"]     # same player, not a new one
    second = _row(sub)
    assert second.display_name == "小明明"
    assert second.last_seen_at >= first.last_seen_at
    assert second.updated_at >= first.updated_at
    assert second.created_at == first.created_at

    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {t2}"})   # same token again: cached
    assert r.status_code == 200
    assert calls == [t1, t2]                                         # LINE asked once per token
