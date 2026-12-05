"""Shared fixtures. Needs DATABASE_URL pointing at a throwaway DB migrated to head; never calls LINE."""
import os                                                            # settings from env
import sys                                                           # import path
from pathlib import Path                                             # backend/ dir

import pytest                                                        # fixtures

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))         # import main, controller, ... from backend/

if not os.getenv("DATABASE_URL"):                                    # core.database refuses to import without it
    pytest.skip("DATABASE_URL not set (throwaway DB only)", allow_module_level=True)   # never the dev DB by accident


class FakeResponse:                                                  # stands in for httpx.Response
    """The parts of httpx.Response that line_auth reads."""

    def __init__(self, status_code: int, body: dict):                # what LINE would answer
        self.status_code = status_code                               # HTTP status
        self._body = body                                            # JSON body

    def json(self) -> dict:                                          # line_auth calls .json()
        return self._body                                            # as given


@pytest.fixture
def fake_line(monkeypatch):                                          # no real LINE calls in tests
    """Replace LINE's verify endpoint: tokens in `users` are valid, every other token is refused."""
    from controller import line_auth                                 # the module that calls LINE

    users: dict[str, dict] = {}                                      # id token -> {"sub", "name"}
    calls: list[str] = []                                            # tokens LINE was asked about

    def post(url, data=None, timeout=None):                          # replaces httpx.post
        assert url == line_auth.VERIFY                               # only the verify endpoint is ever called
        assert data["client_id"] == os.environ["LINE_CHANNEL_ID"]    # our channel
        calls.append(data["id_token"])                               # remember the question
        u = users.get(data["id_token"])                              # known token?
        if not u:                                                    # unknown: refused like LINE does
            return FakeResponse(400, {"error": "invalid_request", "error_description": "Invalid IdToken."})
        return FakeResponse(200, {**u, "exp": 4102444800})           # exp far in the future

    monkeypatch.setenv("LINE_CHANNEL_ID", "test-channel")            # a test channel id
    monkeypatch.setattr(line_auth.httpx, "post", post)               # swap in the fake
    yield users, calls                                               # the test adds tokens to users


# ---------- shared helpers for the game-module tests ----------

import uuid as _uuid                                                 # noqa: E402 - random ids


@pytest.fixture
def admin_h(monkeypatch):                                            # admin API headers
    """Headers for the admin API (a test key, never the real one)."""
    key = f"test-admin-{_uuid.uuid4()}"                              # random test key
    monkeypatch.setenv("ADMIN_KEY", key)                             # the API reads it from env
    return {"X-Admin-Key": key}                                      # send it


@pytest.fixture
def players(fake_line):                                              # make signed-in players, delete them after
    """new(name) -> (headers, player_id): a fresh signed-in player. Deleted afterwards (with everything that cascades;
    approved assets stay, only detached)."""
    from fastapi.testclient import TestClient                        # call the API in-process
    from sqlalchemy import delete                                    # cleanup statement

    from core.database import SessionLocal                           # DB session for cleanup
    from main import api                                             # the app
    from model.player import Player                                  # rows to delete

    users, _ = fake_line                                             # the fake LINE's token table
    client = TestClient(api)                                         # one client
    subs: list[str] = []                                             # LINE subs made here (cleanup by these only)

    def new(name: str = "測試玩家"):                                  # one new player
        sub, tok = f"test-{_uuid.uuid4()}", f"tok-{_uuid.uuid4()}"   # unique LINE sub and token
        users[tok] = {"sub": sub, "name": name}                      # LINE knows this token
        subs.append(sub)                                             # for cleanup
        h = {"Authorization": f"Bearer {tok}"}                       # how the MINI App sends it
        r = client.get("/api/v1/player", headers=h)                  # was /api/v1/me: signs in, creates the player
        assert r.status_code == 200                                  # signed in
        return h, _uuid.UUID(r.json()["id"])                         # headers + player id

    yield new                                                        # the test makes players
    with SessionLocal() as db:                                       # cleanup
        for sub in subs:                                             # only players this test made
            try:
                db.execute(delete(Player).where(Player.line_user_id == sub))   # cascades to their rows
                db.commit()                                          # one at a time
            except Exception:  # noqa: BLE001 - keep cleaning the others; the failure shows up in the test DB
                db.rollback()                                        # session usable again
                raise                                                # and fail loudly
        db.close()                                                   # done


@pytest.fixture
def put_setting(admin_h):                                            # set a setting, restore it after
    """put_setting(key, value): set through the admin API; the old value (or nothing) is restored afterwards."""
    from fastapi.testclient import TestClient                        # call the API in-process

    from main import api                                             # the app

    client = TestClient(api)                                         # one client
    old: dict = {}                                                   # key -> previous value (None = did not exist)

    def put(key, value):                                             # set one setting
        if key not in old:                                           # first time: remember the old value
            r = client.get(f"/api/v1/admin/settings/{key}", headers=admin_h)   # current
            old[key] = r.json() if r.status_code == 200 else None    # or none
        r = client.put(f"/api/v1/admin/settings/{key}", json={"value": value, "note": "test"}, headers=admin_h)   # new
        assert r.status_code == 200                                  # saved

    yield put                                                        # the test sets settings
    for key, prev in old.items():                                    # restore each
        if prev is None:                                             # did not exist before
            client.delete(f"/api/v1/admin/settings/{key}", headers=admin_h)   # remove
        else:                                                        # existed before
            client.put(f"/api/v1/admin/settings/{key}", json={"value": prev["value"], "note": prev["note"]}, headers=admin_h)   # put back


def tkey(prefix: str = "t") -> str:                                  # unique catalog key
    """A unique catalog key for a test (matches ^[a-z][a-z0-9_]{0,63}$)."""
    return f"{prefix}_{_uuid.uuid4().hex[:12]}"                      # e.g. t_3f2a9c1b7d4e


# owner 12-04 (item 9): maids made through the product's own code, shared by every test file (was in test_maid.py;
# the old candidate routes are gone).
import shutil                                                        # copy global files to tmp_path
from sqlalchemy import delete                                        # clean-up of rows this test made


@pytest.fixture
def maids():
    """ids of maids this test made; their player_maid rows and maid rows are removed afterwards."""
    ids: list[str] = []
    yield ids
    from core.database import SessionLocal
    from model.maid import Maid, PlayerMaid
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



@pytest.fixture
def one_maid(global_tmp, maids):
    """One new non-era maid (outfit_render.global_maids: her maid row, no player, nothing queued); her id."""
    from controller import outfit_render                             # the product's own maid maker
    from core.database import SessionLocal                           # throwaway DB
    with SessionLocal() as db:
        (mid,) = outfit_render.global_maids(db, 1)["maids"]
    maids.append(mid)                                                # removed afterwards
    return mid
