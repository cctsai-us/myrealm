"""Time helpers. Every timestamp is a Unix timestamp in milliseconds (BIGINT, UTC), as yoii."""
import time                                                          # wall clock


def now_ms() -> int:
    """Current time in unix ms."""
    return int(time.time() * 1000)
