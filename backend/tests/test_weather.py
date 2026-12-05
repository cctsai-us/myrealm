"""Live weather (owner 12-04): controller/weather.py cache + the district answer. Open-Meteo is never called: the provider
is replaced by a fake; only this test's Redis keys (weather:<test id>) are used and deleted."""
import json                                                          # the test's own files
import uuid                                                          # unique ids

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process

from controller import weather                                       # the code under test
from core.database import SessionLocal                               # a session for direct controller calls
from core.redis import get_redis                                     # delete this test's keys
from main import api                                                 # the app
from model import estate_file, metro_view                            # DIR / FILE pointed at the test's files
from model.weather import KEY                                        # weather:<metro>

client = TestClient(api)                                             # one client
FAKE = {"time": "2026-12-05T04:45", "cloud_cover": 100, "precipitation": 0.0, "visibility": 700.0, "is_day": 0,
        "sunrise": "2026-12-05T06:24", "sunset": "2026-12-05T17:04", "timezone": "Asia/Taipei", "utc_offset_s": 28800,
        "source": "fake"}                                            # this test's weather, local time as the provider gives it


@pytest.fixture
def db():                                                            # one session per test (reads settings only)
    with SessionLocal() as s:
        yield s


@pytest.fixture
def fake(monkeypatch, put_setting):                                  # a fake provider that counts its calls
    calls = []
    monkeypatch.setattr(weather.meteo, "now", lambda lat, lon: calls.append((lat, lon)) or dict(FAKE))
    put_setting("weather_rules", {"ttl_s": 60})                      # restored after the test
    ids: list[str] = []
    yield calls, ids
    for m in ids: get_redis().delete(KEY.format(m))                  # only this test's keys


def test_cached_after_the_first_call(db, fake):
    calls, ids = fake; m = "T" + uuid.uuid4().hex[:10]; ids.append(m)
    assert weather.now(db, m, 1.0, 2.0) == FAKE and weather.now(db, m, 1.0, 2.0) == FAKE
    assert calls == [(1.0, 2.0)]                                     # asked once, then the cache
    assert 0 < get_redis().ttl(KEY.format(m)) <= 60                  # kept ttl_s seconds


def test_provider_error_is_none(db, fake, monkeypatch):
    _, ids = fake; m = "T" + uuid.uuid4().hex[:10]; ids.append(m)
    monkeypatch.setattr(weather.meteo, "now", lambda lat, lon: (_ for _ in ()).throw(RuntimeError("down")))
    assert weather.now(db, m, 1.0, 2.0) is None and get_redis().get(KEY.format(m)) is None   # nothing cached


def test_district_answer_has_weather(tmp_path, monkeypatch, players, fake, put_setting):
    _, ids = fake; m, did = "T" + uuid.uuid4().hex[:10], uuid.uuid4().hex[:12]; ids.append(m)
    (tmp_path / "districts.json").write_text(json.dumps([{"id": did, "metro": m, "center": "c", "cells": []}]), encoding="utf-8")
    (tmp_path / "metro_view.json").write_text(json.dumps([{"metro": m, "center": {"lat": 1.0, "lon": 2.0}, "area": {"heights": None, "radius_m": 1}}]), encoding="utf-8")
    monkeypatch.setattr(estate_file, "DIR", tmp_path); monkeypatch.setattr(metro_view, "FILE", tmp_path / "metro_view.json")
    put_setting("district_rules", {"ew_streets": 1})                 # any rules: restored after the test
    h, _ = players()
    r = client.get(f"/api/v1/player/districts/{did}", headers=h)
    assert r.status_code == 200 and r.json()["weather"] == FAKE      # the live weather, in the answer


def test_provider_asks_local_time_and_sun(monkeypatch):              # the request + the shape, no network
    seen = {}
    class R:                                                         # a fake Open-Meteo answer
        def raise_for_status(self): pass
        def json(self): return {"current": {"time": "2026-12-05T04:45"}, "daily": {"sunrise": ["2026-12-05T06:24"], "sunset": ["2026-12-05T17:04"]},
                                "timezone": "Asia/Taipei", "utc_offset_seconds": 28800}
    monkeypatch.setattr(weather.meteo.httpx, "get", lambda url, params, timeout: seen.update(params) or R())
    w = weather.meteo.now(25.0, 121.5)
    assert seen["timezone"] == "auto" and "sunrise" in seen["daily"] and "sunset" in seen["daily"]   # local zone, today's sun
    assert (w["time"], w["sunrise"], w["sunset"], w["timezone"], w["utc_offset_s"]) == ("2026-12-05T04:45", "2026-12-05T06:24", "2026-12-05T17:04", "Asia/Taipei", 28800)


def test_weather_only_and_every_s(tmp_path, monkeypatch, players, fake, put_setting):
    calls, ids = fake; m, did = "T" + uuid.uuid4().hex[:10], uuid.uuid4().hex[:12]; ids.append(m)
    (tmp_path / "districts.json").write_text(json.dumps([{"id": did, "metro": m, "center": "c", "cells": []}]), encoding="utf-8")
    (tmp_path / "metro_view.json").write_text(json.dumps([{"metro": m, "center": {"lat": 1.0, "lon": 2.0}, "area": {"heights": None, "radius_m": 1}}]), encoding="utf-8")
    monkeypatch.setattr(estate_file, "DIR", tmp_path); monkeypatch.setattr(metro_view, "FILE", tmp_path / "metro_view.json")
    put_setting("district_rules", {"ew_streets": 1})                 # any rules: restored after the test
    h, _ = players()
    assert client.get(f"/api/v1/player/districts/{did}", headers=h).json()["weather_every_s"] == 60   # = weather_rules.ttl_s
    r = client.get(f"/api/v1/player/districts/{did}/weather", headers=h)
    assert r.status_code == 200 and r.json() == {"weather": FAKE}    # the weather only
    assert calls == [(1.0, 2.0)]                                     # second ask = the cached copy
    assert client.get(f"/api/v1/player/districts/nope{did}/weather", headers=h).status_code == 404   # unknown district
