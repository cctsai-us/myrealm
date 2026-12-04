"""NPC character stats by rule (owner 12-03, option A): each stat drawn within level_stat_ranges at the character's level.
Only the SIM uses it for now; the era.json numbers are the fallback when no rule is set. Pure: no settings read here."""
from helper.errors import AppError                                   # 400 on a bad value, as the other setting checks

STATS = ("strength", "intelligence", "endurance", "stamina")         # the four stats (as battle.STATS)
KINDS = {"rift": lambda u: (u.get("rift") or {}).get("list") or [],                       # 斷紋 rifts
         "fig": lambda u: [{**f["maid"], "id": f["id"]} for f in u.get("figure") or [] if f.get("maid")],   # 人物女僕 fig-maids
         "starter": lambda u: (u.get("starter") or {}).get("list") or []}                 # 非時代女僕 starters
MEASURES = ("maid_level", "coin")                                    # what pause / resume compares


def roll(rnd, ranges: dict, stamina_max: float, lv: int) -> dict:
    """One character's four stats at level lv: an integer within [low, high]; stamina without a range = stamina_max (as _top)."""
    r = (ranges or {}).get("stats") or {}
    out = {}
    for k in STATS:
        lo, hi = r[k][str(lv)] if k in r and str(lv) in r[k] else (stamina_max, stamina_max)
        out[k] = rnd.randint(int(lo), int(hi))                       # every integer in the range equally likely
    return out


def check_stat_rules(v) -> None:
    """npc_stat_rules: {rift|fig|starter: "json"|"rule"}; anything else is refused."""
    if not isinstance(v, dict) or set(v) - set(KINDS) or any(x not in ("json", "rule") for x in v.values()):
        raise AppError(400, "npc.stat_rules", "npc_stat_rules：鍵只能是 rift、fig、starter，值只能是 json 或 rule")


def check_npc_rules(v) -> None:
    """npc_rules, the two new keys: head_start_days 0-365; pause {measure, pause_ahead_pct, resume_ahead_pct}, resume < pause."""
    try:
        days = int((v or {}).get("head_start_days") or 0)
        pz = (v or {}).get("pause")
        bad_pause = pz is not None and (pz.get("measure") not in MEASURES
                                        or float(pz["resume_ahead_pct"]) >= float(pz["pause_ahead_pct"]))
    except (TypeError, ValueError, KeyError, AttributeError):        # not numbers / keys missing
        raise AppError(400, "npc.rules", "npc_rules：head_start_days 要是整數，pause 要有 measure、pause_ahead_pct、resume_ahead_pct")
    if not 0 <= days <= 365:
        raise AppError(400, "npc.rules", "head_start_days 要在 0–365")
    if bad_pause:
        raise AppError(400, "npc.rules", "pause.measure 只能是 maid_level 或 coin，且恢復的 % 要小於暫停的 %")
