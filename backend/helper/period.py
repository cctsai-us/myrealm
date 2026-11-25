"""Leaderboard periods: weekly (ISO week, Monday 00:00), monthly and all_time, in the leaderboard's time zone.
A period is (key, starts_at, ends_at) in unix ms, ends_at exclusive. Keys: 2026-W47, 2026-11, all."""
import datetime as dt
import re
from zoneinfo import ZoneInfo

PERIODS = ("weekly", "monthly", "all_time")
ALL_END = 253402300800000                                            # 10000-01-01 UTC: "no end"


def _ms(t: dt.datetime) -> int:
    return int(t.timestamp() * 1000)


def window(period: str, tz: str, at_ms: int | None = None, key: str | None = None) -> tuple[str, int, int]:
    """The period containing at_ms (default now), or the one named by key."""
    zone = ZoneInfo(tz)
    if period == "all_time":
        if key not in (None, "all"):
            raise ValueError(f"bad all_time key {key}")
        return "all", 0, ALL_END
    if key is None:
        now = dt.datetime.fromtimestamp((at_ms if at_ms is not None else dt.datetime.now().timestamp() * 1000) / 1000, zone)
    if period == "weekly":
        if key is not None:
            m = re.fullmatch(r"(\d{4})-W(\d{2})", key)
            if not m:
                raise ValueError(f"bad weekly key {key}")
            start_d = dt.date.fromisocalendar(int(m[1]), int(m[2]), 1)
        else:
            start_d = now.date() - dt.timedelta(days=now.weekday())
        start = dt.datetime.combine(start_d, dt.time(), zone)
        end = dt.datetime.combine(start_d + dt.timedelta(days=7), dt.time(), zone)
        y, w, _ = start_d.isocalendar()
        return f"{y}-W{w:02d}", _ms(start), _ms(end)
    if period == "monthly":
        if key is not None:
            m = re.fullmatch(r"(\d{4})-(\d{2})", key)
            if not m or not 1 <= int(m[2]) <= 12:
                raise ValueError(f"bad monthly key {key}")
            y, mo = int(m[1]), int(m[2])
        else:
            y, mo = now.year, now.month
        start = dt.datetime(y, mo, 1, tzinfo=zone)
        end = dt.datetime(y + (mo == 12), mo % 12 + 1, 1, tzinfo=zone)
        return f"{y}-{mo:02d}", _ms(start), _ms(end)
    raise ValueError(f"bad period {period}")
