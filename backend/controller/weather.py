"""Live weather of a metro (owner 12-04): cached copy, else Open-Meteo at the metro's center; the scene is built from it."""
from controller import setting                                       # weather_rules (cache time)
from model.metro_view import MetroViewRepo                           # the center lat/lon (refresh)
from model.weather import WeatherRepo                                # the only code touching the weather cache
from provider import weather as meteo                                # Open-Meteo


def now(db, metro: str, lat: float, lon: float) -> dict | None:
    """The real weather now; None = API down and nothing cached (the app then draws without weather)."""
    w = WeatherRepo().get(metro)                                     # still fresh?
    if w is not None:
        return w                                                     # no call
    try:
        w = meteo.now(lat, lon)                                      # ask Open-Meteo
    except Exception:  # noqa: BLE001 - any network / HTTP error: no weather this time, never a 500
        return None
    WeatherRepo().put(metro, w, setting.get(db, "weather_rules")["ttl_s"])   # keep it ttl_s seconds
    return w


def refresh(db, metro_id: str) -> dict | None:
    """Admin: drop the cached copy and fetch again at the metro's center (Metros params)."""
    v = MetroViewRepo().get(metro_id)                                # None = no params yet
    WeatherRepo().delete(metro_id)                                   # the old copy goes
    return now(db, metro_id, v["center"]["lat"], v["center"]["lon"]) if v else None
