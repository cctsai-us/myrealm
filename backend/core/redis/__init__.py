"""Redis client, as yoii core/redis: one client per process. Holds only data that can be rebuilt (template lines
loaded through the admin API, recent-chat cache, no-repeat sets); losing it never loses a player's data."""
import os                                                            # REDIS_URL from env (env_run.py), as yoii
from typing import Optional                                          # the cached client may not exist yet

import redis                                                         # redis-py, same package as yoii

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")       # dev default: ai-02's local Redis, db 0

_client: Optional[redis.Redis] = None                                # one per process (each uvicorn worker / the worker)


def get_redis() -> redis.Redis:
    """Lazy-init and memoize the client; strings in and out (decode_responses), JSON is dumped by the caller."""
    global _client                                                   # module-level cache
    if _client is None:                                              # first call in this process
        _client = redis.from_url(REDIS_URL, decode_responses=True)   # connects on first command, not here
    return _client                                                   # same client for every later call
