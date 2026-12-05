"""Admin-editable formulas (owner 12-02): a formula is a short arithmetic text such as "S + won * 2 * fS / (S + fS)".
Only numbers, the given variable names, + - * / ( ), unary -, and min() max() round() int() random(a, b) are allowed
(owner 12-05: int = drop the fraction, random(a, b) = a whole number a..b, both ends in); anything else is
refused. Parsed with Python's ast (mode "eval") and walked by hand: nothing is ever passed to eval()."""
import ast                                                           # the parser only
import operator                                                      # + - * /
import random as _random                                             # random(a, b) in a formula (owner 12-05)

from helper.errors import AppError                                   # 400 on a bad formula

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}   # the 4 operations
_FUN = {"min": min, "max": max, "round": round, "int": int, "random": None}   # the 5 functions (random: see _walk)
MAX_LEN = 500                                                        # a formula longer than this is refused


def check(expr: str, names: set[str]) -> None:
    """400 formula.bad unless `expr` uses only the allowed parts and the variables in `names`."""
    _walk(_parse(expr), {n: 1.0 for n in names}, lambda a, b: a)   # every node visited, nothing computed that can fail


def evaluate(expr: str, values: dict[str, float], pick=None) -> float:
    """The formula's value for these variables. A division by 0 gives 0 (never a crash in a fight).
    pick(a, b): what random(a, b) gives (default: a true random whole number a..b; the admin tables pass each value)."""
    return float(_walk(_parse(expr), values, pick or (lambda a, b: _random.randint(a, b))))


def random_range(expr: str) -> tuple[int, int] | None:
    """(a, b) of the formula's random(a, b) when its two ends are plain numbers; None = no random (the admin tables)."""
    for n in ast.walk(_parse(expr)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "random" and len(n.args) == 2 \
                and all(isinstance(x, ast.Constant) and isinstance(x.value, (int, float)) for x in n.args):
            return int(n.args[0].value), int(n.args[1].value)
    return None


def _parse(expr: str) -> ast.AST:
    if not isinstance(expr, str) or not expr.strip() or len(expr) > MAX_LEN:
        raise AppError(400, "formula.bad", "公式是空的或太長")
    try:
        return ast.parse(expr, mode="eval").body                     # one expression
    except SyntaxError:
        raise AppError(400, "formula.bad", f"公式寫法錯誤：{expr}") from None


def _walk(n: ast.AST, v: dict[str, float], pick) -> float:
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return float(n.value)                                        # a number
    if isinstance(n, ast.Name):
        if n.id not in v:
            raise AppError(400, "formula.bad", f"公式裡沒有這個變數：{n.id}")
        return float(v[n.id])                                        # a variable
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        x = _walk(n.operand, v, pick)
        return -x if isinstance(n.op, ast.USub) else x               # -x / +x
    if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
        a, b = _walk(n.left, v, pick), _walk(n.right, v, pick)
        if isinstance(n.op, ast.Div) and b == 0:
            return 0.0                                               # x / 0 -> 0
        return _BIN[type(n.op)](a, b)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUN and not n.keywords and n.args:
        args = [_walk(x, v, pick) for x in n.args]
        if n.func.id == "random":                                    # random(a, b): a whole number a..b
            if len(args) != 2:
                raise AppError(400, "formula.bad", "random 要兩個數：random(最小, 最大)")
            lo, hi = sorted((int(args[0]), int(args[1])))
            return float(pick(lo, hi))
        if n.func.id == "int":
            return float(int(args[0]))                               # int(x): the fraction dropped
        if n.func.id == "round":
            return float(round(args[0]))                             # round(x): whole number
        return float(_FUN[n.func.id](args))                          # min(a, b, ...) / max(...)
    raise AppError(400, "formula.bad", "公式只能用數字、變數、+ - * / ( )、min、max、round、int、random")
