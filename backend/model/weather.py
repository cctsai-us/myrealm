"""Weather cache (owner 12-04): one Redis key per metro, kept for ttl seconds. WeatherRepo is the only code touching it."""
import json                                                          # stored as JSON text
from core.redis import get_redis                                     # the shared Redis

KEY = "weather:{}"                                                   # weather:Q1867


class WeatherRepo:
    def get(self, metro: str) -> dict | None:
        raw = get_redis().get(KEY.format(metro))                     # None when expired / never fetched
        return json.loads(raw) if raw else None

    def put(self, metro: str, w: dict, ttl: int) -> None:
        get_redis().set(KEY.format(metro), json.dumps(w), ex=ttl)    # gone after ttl: next call fetches again

    def delete(self, metro: str) -> None:
        get_redis().delete(KEY.format(metro))                        # next call fetches again
