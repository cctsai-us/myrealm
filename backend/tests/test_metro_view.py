"""Metros 3D params API (owner 12-04): GET / PUT /api/v1/admin/metros/{id}/view. Uses its own params file and its own
metros setting (restored after), never the repo's data."""
import copy                                                          # one changed copy per case
import uuid                                                          # unique metro ids

import pytest                                                        # parametrised bad cases
from fastapi.testclient import TestClient                            # call the API in-process

from main import api                                                 # the app
from model import metro_view                                         # FILE pointed at the test's file

client = TestClient(api)                                             # one client
N = {"en": "a", "ja": "a", "zh_tw": "a", "zh_cn": "a"}               # a name in 4 languages


def _row() -> dict:                                                  # one valid row, this test's own numbers
    return {"region": None, "center": {"landmark": "L", "lat": 1.0, "lon": 2.0},
            "area": {"radius_m": 100, "terrain": None, "heights": {"n": 1, "h": [7]},
                     "lod": [{"to_m": 40, "detail": "full", "shadow": True}, {"to_m": 100, "detail": "box", "shadow": False}],
                     "hill": {"mode": "skip", "max_slope_deg": 10},
                     "slope": {"on": False, "from_m": 1, "max_slope_deg": 1, "every_m": 1, "floors": [1, 2],
                               "size_m": [1, 2], "colors": ["#111111"], "roof": []}},
            "weather": {"clouds_max": 1, "cloud_height_m": [1, 2], "cloud_size_m": 1, "cloud_segments": 1, "wind_x": 1, "rain_max": 1,
                        "rain_fall_mps": 1, "rain_len_m": 1, "rain_color": "#111111", "rain_alpha": 1, "flash_every_s": [1, 2], "flash_s": 1, "flash_power": 1},
            "camera": {"fov": 1, "fly_s": 1, "start_x": 1, "end_dir": [1, 1, 1], "margin": 1, "min_x": 1, "max_x": 2,
                       "polar_max_deg": 1, "night_exposure": 0.5, "sky_light": 0.5, "eye_m": 1.6, "focus_s": 1.0, "double_tap_ms": 350},
            "blocks": {"cell_m": 1, "block_w": 1, "block_d": 1, "ns_streets": 1, "ew_streets": 1, "buildings_min": 1,
                       "buildings_max": 2, "highrise_share": 0.5, "highrise_floors": [1, 2], "shop_floors": [1, 2],
                       "flat_max_m": 1, "floors_mix": [{"floors": [1, 2], "pct": 100}]},
            "street": {"tree_every": 1, "lamp_every": 1, "cars_per_street": 1, "car_speed": 1, "traffic_rings": 1},
            "tower": {"tiers": 1, "parts_pct": [25, 25, 25, 25]}, "window": {"w": 1, "alpha": 1, "lit_pct": [40, 70]},
            "look": {"floor_h": 1, "ground": "#111111", "street": "#111111", "center": "#111111", "highrise": ["#111111"],
                     "shop": ["#111111"], "forest": "#111111", "window": "#111111", "tree": "#111111", "trunk": "#111111",
                     "lamp": "#111111", "lamp_light": "#111111", "roof": "#111111", "sea": "#111111", "styles": [{"wall": "#111111", "trim": "#111111", "awning": ["#111111", "#111111"], "sign_bg": "#111111", "sign_fg": "#111111", "roof": "flat"}], "cars": ["#111111"]},
            "map": {"max_zoom": 1, "dive_zoom": 1, "dive_s": 1, "fade_s": 1, "label_bg": "#111111", "label_px": 1},
            "buildings": [{"id": "B", "name": N, "model": None, "footprint_m": [1, 2], "floors": 1, "color": None, "fit": "flat"}],
            "placements": [{"building": "B", "lat": 1, "lon": 2, "rot_deg": 0, "by": "admin", "player": None}]}


@pytest.fixture
def metros(tmp_path, monkeypatch, put_setting):                      # one picked and one not-picked metro of this test
    monkeypatch.setattr(metro_view, "FILE", tmp_path / "metro_view.json")   # this test's params file
    on, off = "Q" + uuid.uuid4().hex[:8], "Q" + uuid.uuid4().hex[:8]
    put_setting("metros", {"metros": [{"id": on, "picked": True, "country": "ZZ"}, {"id": off, "picked": False, "country": "ZY"}], "updated_at": 0})   # restored after
    return on, off


def test_put_then_get_reads_back(metros, admin_h):
    on, _ = metros
    assert client.get(f"/api/v1/admin/metros/{on}/view", headers=admin_h).json() == {"view": None}   # nothing saved yet
    r = client.put(f"/api/v1/admin/metros/{on}/view", headers=admin_h, json={**_row(), "metro": "other", "region": "XX", "id": "x", "updated_at": 1})
    assert r.status_code == 200, r.text
    v = client.get(f"/api/v1/admin/metros/{on}/view", headers=admin_h).json()["view"]   # read back
    assert v["region"] == "ZZ"                                       # region = 都市管理's country, not what was sent
    assert v["metro"] == on and len(v["id"]) == 12 and v["id"].isalpha() and v["updated_at"] > 1   # server's id, metro, time
    assert {k: v[k] for k in _row() if k != "region"} == {k: x for k, x in _row().items() if k != "region"}   # every field as sent
    again = client.put(f"/api/v1/admin/metros/{on}/view", headers=admin_h, json=_row()).json()["view"]
    assert again["id"] == v["id"]                                    # a second save keeps the id


def _set(row: dict, path: str, value) -> dict:                       # row with one field changed (dotted path; [i] for lists)
    r = copy.deepcopy(row); keys = path.replace("[", ".").replace("]", "").split("."); t = r
    for k in keys[:-1]: t = t[int(k)] if k.isdigit() else t[k]
    last = keys[-1]
    if value is KeyError: del t[last]                                # KeyError = remove the field
    else: t[int(last) if last.isdigit() else last] = value
    return r


@pytest.mark.parametrize("path,value,where", [
    ("area.lod[1].to_m", KeyError, "area.lod[1].to_m"),              # missing field
    ("look.ground", "red", "look.ground"),                           # not #hex
    ("camera.end_dir", [1, 1], "camera.end_dir"),                    # [float,float,float] given 2
    ("area.radius_m", 1.5, "area.radius_m"),                         # int given a float
    ("buildings[0].model", 3, "buildings[0].model"),                 # str|null given a number
    ("area.lod[1].to_m", 30, "area.lod"),                            # not increasing
    ("area.radius_m", 90, "area.lod"),                               # last layer != radius
    ("weather.rain_color", "blue", "weather.rain_color"),            # not #hex
    ("placements[0].building", "Z", "placements[0].building"),       # not in the catalogue
    ("tower.parts_pct", [25, 25, 25, 24], "tower.parts_pct"),        # sum != 100
])
def test_bad_rows_are_400_with_the_field(metros, admin_h, path, value, where):
    on, _ = metros
    r = client.put(f"/api/v1/admin/metros/{on}/view", headers=admin_h, json=_set(_row(), path, value))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "metro_view.bad"
    assert r.json()["detail"]["message"].startswith(where + "：")     # names the field
    assert not metro_view.FILE.exists()                              # nothing written


def test_not_picked_metro_is_400(metros, admin_h):
    _, off = metros
    for r in (client.get(f"/api/v1/admin/metros/{off}/view", headers=admin_h),
              client.put(f"/api/v1/admin/metros/{off}/view", headers=admin_h, json=_row())):
        assert r.status_code == 400 and r.json()["detail"]["code"] == "metro_view.not_picked"
    assert not metro_view.FILE.exists()                              # nothing written
