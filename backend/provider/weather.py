"""Open-Meteo (owner 12-04 "USE IT"): free, no key; current weather at one point. Only lat/lon are sent."""
import httpx                                                         # HTTP

EP = "https://api.open-meteo.com/v1/forecast"                        # the public endpoint
FIELDS = "cloud_cover,precipitation,visibility,is_day,wind_speed_10m,wind_direction_10m,weather_code,temperature_2m"   # what the scene uses


def now(lat: float, lon: float) -> dict:
    """Current weather at lat/lon: {cloud_cover %, precipitation mm, visibility m, is_day, wind_speed_10m km/h, ...}."""
    r = httpx.get(EP, params={"latitude": lat, "longitude": lon, "current": FIELDS, "timezone": "auto",   # the place's own zone
                              "daily": "sunrise,sunset", "forecast_days": 1}, timeout=20)   # + today's sunrise / sunset, local time
    r.raise_for_status()                                             # 4xx/5xx -> the caller keeps the last cached one
    j = r.json()                                                     # current + daily + the zone Open-Meteo found for lat/lon
    return {**j["current"], "sunrise": j["daily"]["sunrise"][0], "sunset": j["daily"]["sunset"][0],
            "timezone": j["timezone"], "utc_offset_s": j["utc_offset_seconds"], "source": "open-meteo"}   # local time + its zone
