"""商業區 API (owner 12-04): GET /api/v1/player/districts/{id}. Uses its own districts file, never the repo's data."""
import json                                                          # the test's own file
import uuid                                                          # unique ids

from fastapi.testclient import TestClient                            # call the API in-process

from model import estate_file, metro_view                            # DIR / FILE pointed at the test's files
from main import api                                                 # the app

client = TestClient(api)                                             # one client


def _file(tmp_path, monkeypatch, rows):                              # this test's districts.json
    f = tmp_path / "districts.json"                                  # a throwaway file
    f.write_text(json.dumps(rows), encoding="utf-8")                 # the rows this test made
    monkeypatch.setattr(estate_file, "DIR", tmp_path)                # DistrictRepo reads it instead of the repo's
    monkeypatch.setattr(metro_view, "FILE", tmp_path / "metro_view.json")   # no params file: view null


def test_district_with_rules(tmp_path, monkeypatch, players, put_setting):
    did = uuid.uuid4().hex[:12]                                      # this test's district id
    _file(tmp_path, monkeypatch, [{"id": did, "metro": "m-" + did, "center": "c-" + did, "cells": [], "open": False}])
    rules = {"ew_streets": 1, "ns_streets": 3, "buildings_min": 5, "buildings_max": 9}   # this test's own numbers
    put_setting("district_rules", rules)                             # restored after the test
    h, _ = players()                                                 # a signed-in player
    r = client.get(f"/api/v1/player/districts/{did}", headers=h)     # the call
    assert r.status_code == 200 and r.json()["id"] == did            # its district
    assert r.json()["rules"] == rules                                # the rules as set, read back
    assert r.json()["center_at"]["lat"] is None                      # no such metro in the test DB: no position, no guess


def test_district_unknown_is_404(tmp_path, monkeypatch, players):
    _file(tmp_path, monkeypatch, [])                                 # no districts at all
    h, _ = players()                                                 # a signed-in player
    r = client.get("/api/v1/player/districts/nosuchdistrict", headers=h)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "district.none"   # the controller's error


def test_district_current_is_the_first(tmp_path, monkeypatch, players, put_setting):
    a, b = uuid.uuid4().hex[:12], uuid.uuid4().hex[:12]              # two districts of this test
    _file(tmp_path, monkeypatch, [{"id": a, "metro": "m", "center": "c", "cells": []}, {"id": b, "metro": "m", "center": "c", "cells": []}])
    put_setting("district_rules", {"ew_streets": 1})                 # any rules: restored after the test
    h, _ = players()                                                 # a signed-in player
    r = client.get("/api/v1/player/districts/current", headers=h)    # no id
    assert r.status_code == 200 and r.json()["id"] == a              # the first one, not matched as an id
