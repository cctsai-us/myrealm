"""商業區 (owner 12-04): a district = one row of data/estates/districts.json + setting district_rules; the app lays it out."""
from controller import commerce, metro, setting, weather                      # the center landmark (metros DB copy); district_rules; live weather
from helper.errors import AppError                                   # 404
from model.estate_file import DistrictRepo                           # the only reader of districts.json
from model.metro_view import MetroViewRepo                           # the only reader of metro_view.json (Metros page)


def _row(district_id: str) -> dict:                                  # one district of the file; 404 when unknown
    d = next((x for x in DistrictRepo().all() if x["id"] == district_id), None)
    if d is None:
        raise AppError(404, "district.none", "找不到這個商業區")
    return d


def weather_of(db, district_id: str) -> dict:
    """The live weather only (owner 12-04 "every 30min"): the app asks again every weather_every_s; same cached copy."""
    d = _row(district_id); view = MetroViewRepo().get(d["metro"])    # its metro's center
    return {"weather": weather.now(db, d["metro"], view["center"]["lat"], view["center"]["lon"]) if view else None}


def get(db, district_id: str) -> dict:
    """The district, its center landmark and the rules in force; the app draws streets and buildings from these."""
    d = _row(district_id)                                            # 404 when unknown
    m = next((x for x in metro.data(db)["metros"] if x["id"] == d["metro"]), {})   # its metro, as the map pages read it
    c = next((x for x in m.get("landmarks") or [] if x["id"] == d["center"]), {})    # its center landmark (Taipei 101)
    return {**d, "center_at": {"lat": c.get("lat"), "lon": c.get("lon"), "name": c.get("name")},   # where it stands, 4 langs
            "view": (view := MetroViewRepo().get(d["metro"])),       # this metro's params (Metros page); null = not set yet
            "heights": view["area"]["heights"] if view else None,    # metres, saved through the API (no file opened here)
            "terrain_m": view["area"]["radius_m"] * 2 if view else d.get("terrain_m"),   # heights' side = 2 × Metros radius (one source, owner 12-05)
            "weather": weather.now(db, d["metro"], view["center"]["lat"], view["center"]["lon"]) if view else None,   # real, live
            "weather_every_s": setting.get(db, "weather_rules")["ttl_s"],   # the app asks for new weather this often (= the cache time)
            "commerce": commerce.of_metro(db, d["metro"]) if view else [],   # 商業區 + streets (owner 12-05); buildings come after, by id
            "rules": setting.get(db, "district_rules")}              # streets, building counts (the owner's numbers)


def first(db) -> dict:
    """我的莊園 menu (owner 12-04 "add this to my estate"): the first district of the file, shown when no id is given."""
    rows = DistrictRepo().all()                                      # every district
    if not rows:                                                     # none made yet
        raise AppError(404, "district.none", "還沒有商業區")
    return get(db, rows[0]["id"])                                    # same answer as by id


def preview(db, metro_id: str) -> dict:
    """Metros 預覽 (owner 12-04): the metro's first district, the same answer the player gets."""
    d = next((x for x in DistrictRepo().all() if x["metro"] == metro_id), None)   # its district
    if d is None:                                                    # none made for this metro yet
        raise AppError(404, "district.none", "這個都市還沒有商業區")
    return get(db, d["id"])                                          # same as /player/districts/{id}
