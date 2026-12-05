"""經費 (owner 12-03): what an Event, an Attack or a Raid costs, by one admin formula each (setting activity_rules,
{event|attack|raid: {fee: formula}}). Variables: S I E T = my maid, fS fI fE fT = the foe (0 when none: raids),
L = the player's estate level (1 until estates exist), F = the event's era.json mission_fee. Owner 12-05 (Attack):
X = attack_rules.x, Lv / fLv = my maid's / the foe maid's level in the random event's stat, e.g. "X * max(Lv, fLv)".
Pure: no DB."""
from helper import formula                                           # the admin formula tool (check / evaluate)
from helper.errors import AppError                                   # 400 on a bad value

KINDS = ("event", "attack", "raid")                                  # the three activities that cost coins
NAMES = {"S", "I", "E", "T", "fS", "fI", "fE", "fT", "L", "F", "X", "Lv", "fLv"}   # what a fee formula may use (X Lv fLv: owner 12-05)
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


def fee(rules: dict | None, kind: str, me: dict, foe: dict, F: int, L: int = 1, X: float | None = None, Lv: int = 1, fLv: int = 1) -> int | None:
    """Coins it costs (>= 0). me / foe: {stat: value}. None = no formula set, or it uses X and X is not set (the caller
    decides what that means)."""
    expr = ((rules or {}).get(kind) or {}).get("fee")
    if not expr or (X is None and "X" in formula_names(expr)):
        return None
    v = {"L": float(L), "F": float(F), "X": float(X or 0), "Lv": float(Lv or 1), "fLv": float(fLv or 1)}
    for k, c in _V.items():
        v[c], v["f" + c] = float(me.get(k) or 0), float(foe.get(k) or 0)
    return int(max(0, round(formula.evaluate(expr, v))))


def formula_names(expr: str) -> set[str]:
    """The variable names a formula uses (X unset: no fee yet)."""
    import ast                                                       # the formula's own parse (helper.formula checks it)
    return {n.id for n in ast.walk(ast.parse(expr, mode="eval")) if isinstance(n, ast.Name)}


def matrix(rules: dict, kind: str, ranges: dict, stamina_max: float, my_lv: str, F: int, estates: list[int], X: float | None = None) -> list[list[int | None]]:
    """The page's grid: rows = estate levels, columns = foe levels (level_stat_ranges keys); each stat = the middle of
    that level's range, stamina = stamina_max. One fee() per cell: the same function the game uses."""
    lvs = sorted(ranges["stats"]["strength"], key=int)              # the levels the ranges define
    mid = lambda lv: {**{k: sum(ranges["stats"][k][lv]) / 2 for k in ranges["stats"]}, "stamina": stamina_max}   # noqa: E731
    return [[fee(rules, kind, mid(my_lv), mid(f), F, L, X, int(my_lv), int(f)) for f in lvs] for L in estates]   # Lv / fLv: the two levels


# ---------- Attack (owner 12-05): setting attack_rules {x, payout, prob}, 遊戲 › 規則 › 費用 › Attack ----------

def check_attack(value) -> None:
    """400 unless attack_rules is {x: number >= 0 or null, payout: [numbers >= 0], prob: [same count, >= 0, sum 1],
    stamina_left?: {diff_min: [ascending numbers], x: [same count, >= 0]}}."""
    if not isinstance(value, dict) or set(value) - {"x", "payout", "prob", "stamina_left"}:
        raise AppError(400, "attack.keys", "attack_rules 只能有 x、payout、prob、stamina_left")
    sl = value.get("stamina_left") or {}                             # owner 12-05: my stamina left by the points diff
    lo, xs = sl.get("diff_min") or [], sl.get("x") or []
    if not isinstance(sl, dict) or set(sl) - {"diff_min", "x"} or not isinstance(lo, list) or not isinstance(xs, list) or len(lo) != len(xs):
        raise AppError(400, "attack.stamina_left", "剩餘體力表：點差下限和倍數要一樣多列")
    if any(not isinstance(v, (int, float)) for v in lo) or any(not isinstance(v, (int, float)) or v < 0 for v in xs) or lo != sorted(lo):
        raise AppError(400, "attack.stamina_left", "剩餘體力表：點差下限要由小到大，倍數要 0 以上")
    x, pay, prob = value.get("x"), value.get("payout") or [], value.get("prob") or []
    if x is not None and (not isinstance(x, (int, float)) or x < 0):
        raise AppError(400, "attack.x", "X 要是 0 以上的數字")
    if not isinstance(pay, list) or not isinstance(prob, list) or len(pay) != len(prob):
        raise AppError(400, "attack.payout", "派彩倍數和機率要一樣多列")      # owner 12-05: no rows = not set yet (allowed)
    if any(not isinstance(v, (int, float)) or v < 0 for v in pay + prob):
        raise AppError(400, "attack.payout", "派彩倍數和機率要是 0 以上的數字")
    if prob and abs(sum(prob) - 1) > 1e-6:
        raise AppError(400, "attack.prob", f"機率合計要是 1（現在是 {sum(prob):g}）")


def attack_payout(rules: dict | None, rnd) -> float | None:
    """The win's coin multiplier (x the fee), drawn by attack_rules.prob. None = not set."""
    pay, prob = (rules or {}).get("payout") or [], (rules or {}).get("prob") or []
    return float(rnd.choices(pay, weights=prob)[0]) if pay and len(pay) == len(prob) else None

