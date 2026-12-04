"""World map (owner 12-04): a country's 2.5D map picture + its landmark points; tap one -> its 商業區."""
from controller import metro                                         # landmark names (metros DB copy)
from helper.errors import AppError                                   # 404
from model.estate_file import DistrictRepo, MapRepo                  # the only readers of districts.json / maps.json


def get(db, country: str) -> dict:
    """The map of one country: picture URL, sea colour, points with the landmark's name and its district id (or None)."""
    rows = MapRepo().all()                                           # every map
    m = next((x for x in rows if x["country"] == country), None)     # this country
    if m is None or not m.get("image"):                              # no map, or its picture not uploaded yet
        raise AppError(404, "world.none", "這個國家還沒有地圖")
    marks = {l["id"]: l for x in metro.data(db)["metros"] for l in x.get("landmarks") or []}   # every landmark by id
    towns = {d["center"]: d["id"] for d in DistrictRepo().all()}   # center landmark -> district
    pts = [{**p, "name": (marks.get(p["landmark"]) or {}).get("name"), "district": towns.get(p["landmark"])}
           for p in m["points"]]                                     # name in 4 languages; no district = not tappable
    return {**m, "image": f"/api/v1/assets/{m['image']}?w=0", "points": pts}   # the original picture, never a small copy


def first(db) -> dict:
    """我的莊園 (owner 12-04): the first map of the file, shown when no country is given."""
    rows = MapRepo().all()                                           # every map
    if not rows:                                                     # none made yet
        raise AppError(404, "world.none", "還沒有地圖")
    return get(db, rows[0]["country"])                               # same answer as by country
