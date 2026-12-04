"""商業區 (owner 12-04): a district = one row of data/estates/districts.json + setting district_rules; the app lays it out."""
from controller import metro, setting, weather                      # the center landmark (metros DB copy); district_rules; live weather
from helper.errors import AppError                                   # 404
from model.estate_file import DistrictRepo                           # the only reader of districts.json
from model.metro_view import MetroViewRepo                           # the only reader of metro_view.json (Metros page)


def get(db, district_id: str) -> dict:
    """The district, its center landmark and the rules in force; the app draws streets and buildings from these."""
    rows = DistrictRepo().all()                                      # every district
    d = next((x for x in rows if x["id"] == district_id), None)      # this one
    if d is None:                                                    # unknown id
        raise AppError(404, "district.none", "找不到這個商業區")
    m = next((x for x in metro.data(db)["metros"] if x["id"] == d["metro"]), {})   # its metro, as the map pages read it
    c = next((x for x in m.get("landmarks") or [] if x["id"] == d["center"]), {})    # its center landmark (Taipei 101)
    return {**d, "center_at": {"lat": c.get("lat"), "lon": c.get("lon"), "name": c.get("name")},   # where it stands, 4 langs
            "view": (view := MetroViewRepo().get(d["metro"])),       # this metro's params (Metros page); null = not set yet
            "heights": view["area"]["heights"] if view else None,    # metres, saved through the API (no file opened here)
            "weather": weather.now(db, d["metro"], view["center"]["lat"], view["center"]["lon"]) if view else None,   # real, live
            "rules": setting.get(db, "district_rules")}              # streets, building counts (the owner's numbers)


def first(db) -> dict:
    """我的莊園 menu (owner 12-04 "add this to my estate"): the first district of the file, shown when no id is given."""
    rows = DistrictRepo().all()                                      # every district
    if not rows:                                                     # none made yet
        raise AppError(404, "district.none", "還沒有商業區")
    return get(db, rows[0]["id"])                                    # same answer as by id

