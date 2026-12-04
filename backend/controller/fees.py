"""經費 (owner 12-03): what an Event, an Attack or a Raid costs, by one admin formula each (setting activity_rules,
{event|attack|raid: {fee: formula}}). Variables: S I E T = my maid, fS fI fE fT = the foe (0 when none: raids),
L = the player's estate level (1 until estates exist), F = the event's era.json mission_fee. Pure: no DB."""
from helper import formula                                           # the admin formula tool (check / evaluate)
from helper.errors import AppError                                   # 400 on a bad value

KINDS = ("event", "attack", "raid")                                  # the three activities that cost coins
NAMES = {"S", "I", "E", "T", "fS", "fI", "fE", "fT", "L", "F"}       # what a fee formula may use
_V = {"strength": "S", "intelligence": "I", "endurance": "E", "stamina": "T"}   # stat -> its letter (as battle.py)


def check(value) -> None:
    """400 unless activity_rules is {event|attack|raid: {fee: formula}} with valid formulas (setting PUT)."""
    if not isinstance(value, dict) or set(value) - set(KINDS):
        raise AppError(400, "fees.keys", "activity_rules 只能有 event、attack、raid")
    for k, v in value.items():
        if not isinstance(v, dict) or set(v) - {"fee"}:
            raise AppError(400, "fees.keys", f"activity_rules.{k} 只能有 fee")
        if v.get("fee"):
            formula.check(v["fee"], NAMES)                           # bad formula: refused, never stored


def fee(rules: dict | None, kind: str, me: dict, foe: dict, F: int, L: int = 1) -> int | None:
    """Coins it costs (>= 0). me / foe: {stat: value}. None = no formula set (the caller decides what that means)."""
    expr = ((rules or {}).get(kind) or {}).get("fee")
    if not expr:
        return None
    v = {"L": float(L), "F": float(F)}
    for k, c in _V.items():
        v[c], v["f" + c] = float(me.get(k) or 0), float(foe.get(k) or 0)
    return int(max(0, round(formula.evaluate(expr, v))))


def matrix(rules: dict, kind: str, ranges: dict, stamina_max: float, my_lv: str, F: int, estates: list[int]) -> list[list[int | None]]:
    """The page's grid: rows = estate levels, columns = foe levels (level_stat_ranges keys); each stat = the middle of
    that level's range, stamina = stamina_max. One fee() per cell: the same function the game uses."""
    lvs = sorted(ranges["stats"]["strength"], key=int)              # the levels the ranges define
    mid = lambda lv: {**{k: sum(ranges["stats"][k][lv]) / 2 for k in ranges["stats"]}, "stamina": stamina_max}   # noqa: E731
    return [[fee(rules, kind, mid(my_lv), mid(f), F, L) for f in lvs] for L in estates]
