"""World map API (owner 12-04): GET /api/v1/player/maps/{country}. Uses its own maps / districts files, never the repo's data."""
import json                                                          # the test's own files
import uuid                                                          # unique ids

from fastapi.testclient import TestClient                            # call the API in-process
from model import estate_file, metro_view                            # DIR / FILE pointed at the test's files
from main import api                                                 # the app

client = TestClient(api)                                             # one client


def _files(tmp_path, monkeypatch, maps, districts):                  # this test's maps.json + districts.json
    for rows, name in ((maps, "maps.json"), (districts, "districts.json")):
        (tmp_path / name).write_text(json.dumps(rows), encoding="utf-8")   # the rows this test made
    monkeypatch.setattr(estate_file, "DIR", tmp_path)                # MapRepo / DistrictRepo read them instead of the repo's
    monkeypatch.setattr(metro_view, "FILE", tmp_path / "metro_view.json")   # this test's params file


def test_map_points_carry_their_district(tmp_path, monkeypatch, players):
    c, mark, did, img = "T" + uuid.uuid4().hex[:6], "L" + uuid.uuid4().hex[:8], uuid.uuid4().hex[:12], str(uuid.uuid4())
    _files(tmp_path, monkeypatch,
           [{"id": "m", "country": c, "image": img, "sea": "#000000", "points": [{"landmark": mark, "x": 0.5, "y": 0.1},
                                                                               {"landmark": "other", "x": 0.2, "y": 0.9}]}],
           [{"id": did, "metro": "m", "center": mark, "cells": [], "terrain": None}])
    h, _ = players()                                                 # a signed-in player
    r = client.get(f"/api/v1/player/maps/{c}", headers=h)            # the call
    assert r.status_code == 200 and r.json()["image"] == f"/api/v1/assets/{img}?w=0"   # the original picture
    p = r.json()["points"]                                           # the two points, in file order
    assert p[0]["district"] == did and p[1]["district"] is None      # only the landmark with a district is tappable


def test_map_unknown_or_without_picture_is_404(tmp_path, monkeypatch, players):
    c = "T" + uuid.uuid4().hex[:6]                                   # this test's country
    _files(tmp_path, monkeypatch, [{"id": "m", "country": c, "image": None, "points": []}], [])   # picture not uploaded yet
    h, _ = players()
    for country in (c, "NOSUCH"):                                    # no picture / no map at all
        r = client.get(f"/api/v1/player/maps/{country}", headers=h)
        assert r.status_code == 404 and r.json()["detail"]["code"] == "world.none"


def test_district_heights_from_view(tmp_path, monkeypatch, players, put_setting):
    monkeypatch.setattr("controller.weather.now", lambda db, m, lat, lon: None)   # no weather call in this test
    a, b = uuid.uuid4().hex[:12], uuid.uuid4().hex[:12]              # two districts: one metro with params, one without
    _files(tmp_path, monkeypatch, [], [{"id": a, "metro": "m1", "center": "c", "cells": []},
                                       {"id": b, "metro": "m2", "center": "c", "cells": []}])
    hs = {"n": 2, "h": [1, 2, 3, 4]}                                 # this test's heights
    (tmp_path / "metro_view.json").write_text(json.dumps([{"metro": "m1", "center": {"lat": 1.0, "lon": 2.0}, "area": {"heights": hs}}]), encoding="utf-8")
    put_setting("district_rules", {"ew_streets": 1})                 # any rules: restored after the test
    h, _ = players()
    r = client.get(f"/api/v1/player/districts/{a}", headers=h).json()
    assert r["heights"] == hs and r["view"]["metro"] == "m1"         # heights come from the metro's view
    r = client.get(f"/api/v1/player/districts/{b}", headers=h).json()
    assert r["heights"] is None and r["view"] is None                # no view: flat, nothing else guessed


def test_map_current_is_the_first(tmp_path, monkeypatch, players):
    a, b = "T" + uuid.uuid4().hex[:6], "T" + uuid.uuid4().hex[:6]    # two countries of this test
    _files(tmp_path, monkeypatch, [{"id": "m1", "country": a, "image": "i1", "points": []},
                                   {"id": "m2", "country": b, "image": "i2", "points": []}], [])
    h, _ = players()
    r = client.get("/api/v1/player/maps/current", headers=h)         # no country
    assert r.status_code == 200 and r.json()["country"] == a         # the first one, not matched as a country
