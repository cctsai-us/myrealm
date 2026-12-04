"""玩家等級 (owner 12-04): xp from what a player did and got (the SIM's list), level from setting player_level_rules
{xp: {code: points per count / per unit}, need: formula of N, max}. Pure: no DB, no settings read here."""
import re                                                            # pay:<currency> codes

from helper import formula                                           # the admin formula tool (check / evaluate)
from helper.errors import AppError                                   # 400 on a bad value

ACTS = ("visit", "spin", "event", "attack", "raid", "claim", "train", "hire", "skip", "wage", "gift", "buy_gems", "buy_goods")   # 動作: counts
WINS = ("event_win", "event_lose", "attack_win", "first_win", "offer", "level_up", "raid_hit", "maid_left")   # 結果: counts
SUMS = ("coin_slot", "coin_battle", "coin_raid", "gem_in", "prize_tokens", "coin_fee", "coin_training", "coin_wage",
        "gem_out", "coin_goods", "gem_goods")                       # 結果: amounts (per 1 unit)
PAY = re.compile(r"^pay:[A-Z]{3}$")                                  # 買鑽石包花的真錢, per currency (pay_order.currency)


def check(v) -> None:
    """400 unless {xp: {known code: number}, need: formula of N, max: int >= 1}."""
    ok = isinstance(v, dict) and set(v) <= {"xp", "need", "max"} and isinstance(v.get("xp") or {}, dict)
    known = set(ACTS + WINS + SUMS)
    if ok:
        ok = all((k in known or PAY.match(k)) and isinstance(x, (int, float)) and not isinstance(x, bool)
                 for k, x in (v.get("xp") or {}).items())            # negative allowed (e.g. maid_left)
    if ok and v.get("max") is not None:
        ok = isinstance(v["max"], int) and not isinstance(v["max"], bool) and v["max"] >= 1
    if not ok:
        raise AppError(400, "level.rules", "player_level_rules 要是 {xp: {代號: 數字}, need: 公式, max: 1 以上的整數}")
    if v.get("need"):
        formula.check(v["need"], {"N"})                              # bad formula: refused, never stored


def xp(rules: dict | None, counts: dict) -> float:
    """Total xp: each code's count (or amount) times its points; codes not set give 0."""
    pts = (rules or {}).get("xp") or {}
    return sum(float(pts.get(k) or 0) * float(n) for k, n in counts.items())


def level(rules: dict | None, total: float) -> int | None:
    """The highest N (1..max) whose need(N) <= total; None while need or max is unset."""
    r = rules or {}
    if not r.get("need") or not r.get("max"):
        return None
    return max([1] + [n for n in range(2, int(r["max"]) + 1) if formula.evaluate(r["need"], {"N": float(n)}) <= total])
