"""Shared fixtures. Needs DATABASE_URL pointing at a throwaway DB migrated to head; never calls LINE."""
import os                                                            # settings from env
import sys                                                           # import path
from pathlib import Path                                             # backend/ dir

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))         # import main, controller, ... from backend/

if not os.getenv("DATABASE_URL"):                                    # core.database refuses to import without it
    pytest.skip("DATABASE_URL not set (throwaway DB only)", allow_module_level=True)


class FakeResponse:
    """The parts of httpx.Response that line_auth reads."""

    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self._body = body

    def json(self) -> dict:
        return self._body


@pytest.fixture
def fake_line(monkeypatch):
    """Replace LINE's verify endpoint: tokens in `users` are valid, every other token is refused."""
    from controller import line_auth

    users: dict[str, dict] = {}                                      # id token -> {"sub", "name"}
    calls: list[str] = []                                            # tokens LINE was asked about

    def post(url, data=None, timeout=None):
        assert url == line_auth.VERIFY                               # only the verify endpoint is ever called
        assert data["client_id"] == os.environ["LINE_CHANNEL_ID"]
        calls.append(data["id_token"])
        u = users.get(data["id_token"])
        if not u:
            return FakeResponse(400, {"error": "invalid_request", "error_description": "Invalid IdToken."})
        return FakeResponse(200, {**u, "exp": 4102444800})           # exp far in the future

    monkeypatch.setenv("LINE_CHANNEL_ID", "test-channel")
    monkeypatch.setattr(line_auth.httpx, "post", post)
    yield users, calls


# ---------- shared helpers for the game-module tests ----------

import uuid as _uuid                                                 # noqa: E402


@pytest.fixture
def admin_h(monkeypatch):
    """Headers for the admin API (a test key, never the real one)."""
    key = f"test-admin-{_uuid.uuid4()}"
    monkeypatch.setenv("ADMIN_KEY", key)
    return {"X-Admin-Key": key}


@pytest.fixture
def players(fake_line):
    """new(name) -> (headers, player_id): a fresh signed-in player. Deleted afterwards (with everything that cascades;
    approved assets stay, only detached)."""
    from fastapi.testclient import TestClient
    from sqlalchemy import delete, select

    from core.database import SessionLocal
    from main import api
    from model.player import Player

    users, _ = fake_line
    client = TestClient(api)
    subs: list[str] = []

    def new(name: str = "測試玩家"):
        sub, tok = f"test-{_uuid.uuid4()}", f"tok-{_uuid.uuid4()}"
        users[tok] = {"sub": sub, "name": name}
        subs.append(sub)
        h = {"Authorization": f"Bearer {tok}"}
        r = client.get("/api/v1/me", headers=h)
        assert r.status_code == 200
        return h, _uuid.UUID(r.json()["id"])

    yield new
    with SessionLocal() as db:
        for sub in subs:
            try:
                db.execute(delete(Player).where(Player.line_user_id == sub))
                db.commit()
            except Exception:  # noqa: BLE001 - keep cleaning the others; the failure shows up in the test DB
                db.rollback()
                raise
        db.close()


@pytest.fixture
def put_setting(admin_h):
    """put_setting(key, value): set through the admin API; the old value (or nothing) is restored afterwards."""
    from fastapi.testclient import TestClient

    from main import api

    client = TestClient(api)
    old: dict = {}

    def put(key, value):
        if key not in old:
            r = client.get(f"/api/v1/admin/settings/{key}", headers=admin_h)
            old[key] = r.json() if r.status_code == 200 else None
        r = client.put(f"/api/v1/admin/settings/{key}", json={"value": value, "note": "test"}, headers=admin_h)
        assert r.status_code == 200

    yield put
    for key, prev in old.items():
        if prev is None:
            client.delete(f"/api/v1/admin/settings/{key}", headers=admin_h)
        else:
            client.put(f"/api/v1/admin/settings/{key}", json={"value": prev["value"], "note": prev["note"]}, headers=admin_h)


def tkey(prefix: str = "t") -> str:
    """A unique catalog key for a test (matches ^[a-z][a-z0-9_]{0,63}$)."""
    return f"{prefix}_{_uuid.uuid4().hex[:12]}"
