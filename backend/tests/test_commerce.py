"""商業區 API (owner 12-05): areas + grid streets, building import / build / change / tear down, the player's list.
Uses its own Metros params file and its own metro id; deletes its own areas (by id) after."""
import json                                                          # the test's params file
import uuid                                                          # unique metro ids

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process

from main import api                                                 # the app
from model import metro_view                                         # FILE pointed at the test's file

client = TestClient(api)                                             # one client
N = {"en": "a", "ja": "a", "zh_tw": "a", "zh_cn": "a"}               # 4 languages


@pytest.fixture
def area(tmp_path, monkeypatch, admin_h):                            # one metro with a center, one square area around it
    m = "Q" + uuid.uuid4().hex[:8]; f = tmp_path / "metro_view.json"
    f.write_text(json.dumps([{"metro": m, "center": {"landmark": "L", "lat": 10.0, "lon": 20.0}}]))
    monkeypatch.setattr(metro_view, "FILE", f)                       # this test's params
    d = 0.003                                                        # ±~330 m
    row = {"metro": m, "name": N, "boundary": [[10 + d, 20 - d], [10 + d, 20 + d], [10 - d, 20 + d], [10 - d, 20 - d]],
           "streets": [{"osm": 1, "name": {"en": "Main St", "ja": "", "zh_tw": "主街", "zh_cn": ""}, "kind": "primary", "w_m": 20, "pts": [[10.0, 19.99], [10.0, 19.999], [10.0, 20.001], [10.0, 20.01]]}],   # crosses the boundary
           "kind_w_m": {"primary": 20}, "plot_w_m": 14, "gap_m": 2, "landmarks": ["L"]}
    made = []
    yield row, made, m
    from core.database import SessionLocal                           # cleanup: this test's areas only (buildings cascade)
    from model.estate_commerce import Commerce
    with SessionLocal() as db:
        for cid in made: db.delete(db.get(Commerce, cid))
        db.commit()


def _b(**k) -> dict:                                                 # one building as the admin sends it
    return {"address": None, "lat": 10.001, "lon": 20.001, "rot_deg": 90, "w_m": 9, "d_m": 12, "floors": 4, "style": 0, "model": None,
            "sign": None, "status": "vacant", "leasing": True, "lessee": None, **k}


def test_area_streets_buildings_and_player(area, admin_h, players):
    row, made, m = area
    r = client.post("/api/v1/admin/commerce", headers=admin_h, json=row); assert r.status_code == 200, r.text
    c = r.json()["commerce"]; made.append(c["id"])
    assert len(c["id"]) == 12 and c["id"].isalpha() and {k: c[k] for k in row} == row   # every field as sent
    L = c["layout"]["streets"]; assert len(L) == 1 and L[0]["w"] == 20 and L[0]["kind"] == "primary"
    assert len(L[0]["pts"]) == 2 and all(100 < abs(x) < 120 and abs(z) < 1 for x, z in L[0]["pts"])   # only the middle piece (inside), in metres
    r = client.post(f"/api/v1/admin/commerce/{c['id']}/buildings/import", headers=admin_h, json=[_b(), _b(floors=20, id="x")])
    assert r.status_code == 200 and r.json() == {"count": 2}, r.text
    h, _ = players(); got = client.get(f"/api/v1/player/commerce/{c['id']}/buildings", headers=h).json()["buildings"]
    assert sorted(b["floors"] for b in got) == [4, 20] and all(len(b["id"]) == 12 and b["id"] != "x" for b in got)   # server ids
    one = client.post(f"/api/v1/admin/commerce/{c['id']}/buildings", headers=admin_h, json=_b(floors=2)).json()["building"]   # 蓋
    sign = {"text": N, "bg": "#ffffff", "fg": "#000000"}
    ch = client.patch(f"/api/v1/admin/buildings/{one['id']}", headers=admin_h, json={"sign": sign, "status": "leased",
                      "lessee": {"kind": "maid", "id": "m1"}}).json()["building"]   # 改
    assert ch["sign"] == sign and ch["lessee"] == {"kind": "maid", "id": "m1"} and ch["built_at"] == one["built_at"] and ch["floors"] == 2
    assert client.delete(f"/api/v1/admin/buildings/{one['id']}", headers=admin_h).json() == {"deleted": one["id"]}   # 拆
    assert len(client.get(f"/api/v1/admin/commerce/{c['id']}/buildings", headers=admin_h).json()["buildings"]) == 2   # read back


def test_bad_rows_are_400(area, admin_h):
    row, made, _ = area
    r = client.post("/api/v1/admin/commerce", headers=admin_h, json={**row, "kind_w_m": {"primary": "wide"}})
    assert r.status_code == 400 and r.json()["detail"]["message"].startswith("kind_w_m.primary：")   # names the field
    c = client.post("/api/v1/admin/commerce", headers=admin_h, json=row).json()["commerce"]; made.append(c["id"])
    r = client.post(f"/api/v1/admin/commerce/{c['id']}/buildings/import", headers=admin_h, json=[_b(), _b(sign={"bg": "#fff"})])
    assert r.status_code == 400 and r.json()["detail"]["code"] == "building.bad" and r.json()["detail"]["message"].startswith("sign.text：")
    assert client.get(f"/api/v1/admin/commerce/{c['id']}/buildings", headers=admin_h).json() == {"buildings": []}   # nothing written


def test_squares_place_and_replace(area, admin_h):                   # owner 12-05: squares along named streets, address = square_id_n
    row, made, _ = area
    c = client.post("/api/v1/admin/commerce", headers=admin_h, json=row).json()["commerce"]; made.append(c["id"]); u = f"/api/v1/admin/commerce/{c['id']}"
    assert client.post(f"{u}/plots/build", headers=admin_h, json={"setback_m": -1}).status_code == 400
    n = client.post(f"{u}/plots/build", headers=admin_h, json={"setback_m": 4}).json()["count"]
    ps = client.get(f"{u}/plots", headers=admin_h).json()["plots"]; assert len(ps) == n > 4
    one = [p for p in ps if p["side"] == -1]; two = [p for p in ps if p["side"] == 1]
    assert [p["no"] for p in sorted(ps, key=lambda p: p["no"])] == list(range(1, n + 1)) and one and two   # 1.. up one side, back the other
    assert all(p["square_id"] == f"主街{p['no']}" and p["w_m"] == 14 and p["building"] is None for p in ps)
    assert {round(p["rot_deg"]) % 360 for p in one} | {round(p["rot_deg"]) % 360 for p in two} == {0, 180}   # E-W street: fronts face N / S
    r = client.post(f"{u}/place", headers=admin_h, json={**_b(floors=2), "square_id": "主街3", "n": 2, "lat": 0, "rot_deg": 7})
    assert r.status_code == 200, r.text; b, ck = r.json()["building"], r.json()["check"]
    assert b["address"] == "主街3_2" and b["w_m"] == 26 and b["floors"] == 2 and b["rot_deg"] != 7 and b["lat"] != 0 and ck["ok"], ck   # geometry from the squares
    mine = {p["square_id"]: p["building"] for p in client.get(f"{u}/plots", headers=admin_h).json()["plots"]}
    assert mine["主街3"] == mine["主街4"] == b["id"] and mine["主街5"] is None
    b2 = client.post(f"{u}/place", headers=admin_h, json={**_b(), "square_id": "主街4", "n": 1}).json()["building"]   # on top of the first
    left = client.get(f"{u}/buildings", headers=admin_h).json()["buildings"]
    assert [x["id"] for x in left] == [b2["id"]] and b2["w_m"] == 12                                      # the old one torn down
    mine = {p["square_id"]: p["building"] for p in client.get(f"{u}/plots", headers=admin_h).json()["plots"]}
    assert mine["主街3"] is None and mine["主街4"] == b2["id"]
    assert client.post(f"{u}/place", headers=admin_h, json={**_b(), "square_id": f"主街{n}", "n": 2}).status_code == 400   # past the end
    r = client.post(f"{u}/buildings/import", headers=admin_h, json=[_b(address="主街1_1"), _b(address="主街1_2")])
    assert r.status_code == 400 and "占用" in r.json()["detail"]["message"]                               # one square, two buildings
    r = client.post(f"{u}/buildings/import", headers=admin_h, json=[_b(address="主街1_2"), _b()]); assert r.json() == {"count": 2}
    mine = {p["square_id"]: p["building"] for p in client.get(f"{u}/plots", headers=admin_h).json()["plots"]}
    assert mine["主街1"] and mine["主街1"] == mine["主街2"] and mine["主街4"] is None                     # import re-takes squares
