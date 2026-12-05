"""Real stars (owner 12-04 "B"): PUT /api/v1/admin/stars, GET /api/v1/player/stars. Uses its own file, never the repo's data."""
from fastapi.testclient import TestClient                            # call the API in-process

from main import api                                                 # the app
from model import stars                                              # FILE pointed at the test's file

client = TestClient(api)                                             # one client
ROWS = [{"ra_deg": 1.5, "dec_deg": -2.5, "mag": 3.0, "bv": None}, {"ra_deg": 4.0, "dec_deg": 5.0, "mag": -1.0, "bv": 0.5}]   # this test's own two


def test_import_then_read_back(tmp_path, monkeypatch, admin_h, players):
    monkeypatch.setattr(stars, "FILE", tmp_path / "stars.json")      # this test's file
    r = client.put("/api/v1/admin/stars", headers=admin_h, json=ROWS)
    assert r.status_code == 200 and r.json() == {"count": 2}, r.text
    h, _ = players()
    assert client.get("/api/v1/player/stars", headers=h).json() == {"stars": ROWS}   # every field as sent


def test_missing_field_is_400(tmp_path, monkeypatch, admin_h):
    monkeypatch.setattr(stars, "FILE", tmp_path / "stars.json")
    r = client.put("/api/v1/admin/stars", headers=admin_h, json=[{"ra_deg": 1, "dec_deg": 2, "bv": None}])
    assert r.status_code == 400 and r.json()["detail"]["code"] == "stars.bad"
    assert r.json()["detail"]["message"].startswith("[0].mag：")      # names the field
    assert not (tmp_path / "stars.json").exists()                    # nothing written


def test_players_only(tmp_path, monkeypatch):
    monkeypatch.setattr(stars, "FILE", tmp_path / "stars.json")
    assert client.get("/api/v1/player/stars").status_code in (401, 403)   # not signed in
