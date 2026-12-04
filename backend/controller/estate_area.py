"""莊園範圍 (owner 12-03): where an estate may stand around its metro. Rule = setting estate_area_rules
{r1_km, r2_km, max_alt_m, tries}, or the metro's own metros.json estate_area. A point is drawn uniformly in the ring
r1..r2 km, kept only on land at or below max_alt_m (terrain: setting estate_terrain {country: folder}); owner 12-03 option 1:
a metro whose country has no terrain cannot have estates yet. Reads files only; never writes."""
import json                                                          # meta.json
import math                                                          # ring geometry
import random                                                        # the draw
from functools import lru_cache                                      # one terrain load per folder
from pathlib import Path                                             # terrain folder

import numpy as np                                                   # height.npy (backend requirement)

from controller import metro, setting                                # metros.json, settings
from helper.errors import AppError                                   # {"code","message"} errors

KM_PER_DEG = 111.32                                                  # km per degree of latitude (WGS84 mean)


@lru_cache(maxsize=8)
def _terrain(folder: str) -> tuple[dict, np.ndarray]:
    """meta.json (west/north/per_degree/rows/cols) + height.npy (metres; <=0 = sea) of one country."""
    p = Path(folder)
    return json.loads((p / "meta.json").read_text(encoding="utf-8")), np.load(p / "height.npy")


def _metro(db, metro_id: str) -> dict:
    m = next((m for m in metro.data(db)["metros"] if m["id"] == metro_id), None)   # the row
    if m is None:
        raise AppError(404, "metro.not_found", "找不到這個都市")
    return m


def rule(db, metro_id: str) -> dict:
    """The metro's own estate_area keys over the default (setting estate_area_rules)."""
    return {**setting.get(db, "estate_area_rules"), **(_metro(db, metro_id).get("estate_area") or {})}


def _height(meta: dict, hm: np.ndarray, lat: float, lon: float) -> float | None:
    """Metres at lat/lon, None outside the terrain grid."""
    i, j = int((meta["north"] - lat) * meta["per_degree"]), int((lon - meta["west"]) * meta["per_degree"])   # row, col
    return float(hm[i, j]) if 0 <= i < meta["rows"] and 0 <= j < meta["cols"] else None


def pick(db, metro_id: str) -> dict:
    """One point by the rule: {lat, lon, alt_m, km}. 400 metro.no_terrain / estate_area.no_point."""
    m, r = _metro(db, metro_id), rule(db, metro_id)
    folder = (setting.get(db, "estate_terrain", {}) or {}).get(m["country"])   # owner 12-03: option 1
    if not folder:
        raise AppError(400, "metro.no_terrain", "這個國家還沒有地形資料，暫時不能放莊園")
    meta, hm = _terrain(folder)
    for _ in range(int(r["tries"])):                                 # invalid points are drawn again
        t = random.uniform(0, 2 * math.pi)                           # direction
        km = math.sqrt(random.uniform(r["r1_km"] ** 2, r["r2_km"] ** 2))   # uniform over the ring's area
        lat = m["lat"] + km * math.sin(t) / KM_PER_DEG
        lon = m["lon"] + km * math.cos(t) / (KM_PER_DEG * math.cos(math.radians(m["lat"])))
        h = _height(meta, hm, lat, lon)
        if h is not None and 0 < h <= r["max_alt_m"]:                # land, not too high
            return {"lat": round(lat, 6), "lon": round(lon, 6), "alt_m": round(h), "km": round(km, 2)}
    raise AppError(400, "estate_area.no_point", "照這個範圍抽不到合格的位置，請放寬範圍")
