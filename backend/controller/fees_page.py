"""The 費用 page (owner 12-03): grids for fee formulas typed but not saved. Reads the stat ranges and stamina_max through
the setting controller, then fees.matrix() per activity (the same fee() the game uses)."""
from controller import era, fees, setting                            # era.json per era; the rule; settings (Repo inside)
from helper.errors import AppError                                   # 409 when the ranges are not set


def preview(db, body: dict) -> dict:
    """body: {rules: activity_rules draft, era: code (owner 12-05), my_level: "1", F: int, estates: [1..]} -> {event|attack|raid: rows x cols}."""
    fees.check(body.get("rules") or {})                              # a bad draft: the same 400 as 儲存
    ranges = setting.get(db, "level_stat_ranges", None)
    if not ranges:
        raise AppError(409, "fees.no_ranges", "level_stat_ranges 還沒設")
    smax = float(setting.get(db, "stamina_max", 0) or 0)             # stamina in the grid = the bar's top
    est = [int(x) for x in body.get("estates") or []]                # estate levels to try (rows)
    X = (setting.for_era(db, "attack_rules", body.get("era") or None, None, None) or {}).get("x")   # owner 12-05: the picked era's Attack X
    return {k: fees.matrix(body.get("rules") or {}, k, ranges, smax, str(body.get("my_level") or "1"), int(body.get("F") or 0), est, X)
            for k in fees.KINDS}


def era_fees(db) -> list[dict]:
    """① 各時代 Event 經費 (owner 12-03): per era, its published events' era.json mission_fee — count, min, mean, max.
    Read on the server (an era.json is ~1.4 MB); only this small table goes to the page."""
    out = []
    for e in era.eras(db):                                           # every era, as the 時代 page lists them
        d = era.get_data(db, e["code"]) or {}
        fs = [int(ev["mission_fee"]) for s in d.get("sites") or [] for ev in s.get("events") or []
              if ev.get("status") == "published" and ev.get("mission_fee") is not None]   # the events players get
        out.append({"code": e["code"], "name": e["name"], "n": len(fs), "min": min(fs, default=None),
                    "avg": sum(fs) / len(fs) if fs else None, "max": max(fs, default=None)})
    return out


def era_events(db, code: str) -> list[dict]:
    """One era's events for the 費用 page (owner 12-03): site, event id, title, status, mission_fee (era.json, read only) and
    sim_fee (setting econ_fee_overrides: the SIM's fee, None = era.json). Only this small list goes to the page."""
    d = era.get_data(db, code)
    if not d:
        raise AppError(404, "fees.no_era", f"沒有時代 {code}")
    ov = (setting.get(db, "econ_fee_overrides", None) or {}).get(code) or {}   # owner 12-03: SIM-only fees
    return [{"site": s.get("name") or {}, "id": e["id"], "title": e.get("title") or {}, "status": e.get("status"),
             "mission_fee": e.get("mission_fee"), "sim_fee": ov.get(e["id"])} for s in d.get("sites") or [] for e in s.get("events") or []]
