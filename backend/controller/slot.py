"""The slot machine (planning doc 「核心玩法：拉霸機」, owner 11-29). Three reels; the server draws every symbol from each
reel's own weights; maids do not change the odds. The paytable pays: "three" = three of that symbol, "two" = exactly
two, "one" = exactly one, "each" = per cell of that symbol (only when no "three" row paid and no "two" / "one" row of
that symbol paid: owner 12-03, multiples pay, singles are dropped). A bet uses that many spins and multiplies the
rows marked times_bet. Spins come back every hour (lazy: counted when the player looks or spins).
Everything is in backend/data/global/slot.json (templates/global/slot.json), checked in; the DB keeps a copy in the
setting "slot" (import / save on the admin 拉霸機 page write both). Balances are PBL points, each change one ledger row
with an idempotency key, so a retried spin never pays twice. Odds are exact (all symbol combinations enumerated)."""
import itertools
import json
import secrets                                                       # the draw (never random.random)
import uuid
from pathlib import Path

from controller import pbl, player, setting                          # points ledger; the player log; the DB copy
from helper.errors import AppError
from helper.time import now_ms
from core.redis import get_redis                                     # spin rate limit

FILE = Path(__file__).resolve().parents[1] / "data" / "global" / "slot.json"
KEY = "slot"                                                         # setting key of the DB copy
KINDS = ("coin", "spin", "talisman", "sortie", "raid", "capsule", "scroll")   # PBL point kinds the slot pays
MATCHES = ("three", "two", "one", "each")                            # one: owner 12-03 (coin_one)


def cfg(db) -> dict:
    return setting.get(db, KEY)


def _bal(db, pid) -> dict:
    b = {x["kind"]: x["balance"] for x in pbl.balances(db, pid)["balances"]}
    return {k: int(b.get(k, 0)) for k in KINDS}


def _refill(db, pid, c: dict) -> dict:
    """New player: the first spins. Then +per_hour spins per hour up to max, counted from the last grant (lazy)."""
    sp = c["spins"]
    step = int(3600_000 / sp["per_hour"])                            # ms per spin
    last = pbl.last_txn_at(db, pid, "spin", ("initial", "refill"))
    if last is None:                                                 # never had spins
        pbl.award_points(db, pid, "spin", int(sp["initial"]), "initial", f"spin:initial:{pid}")
        last = now_ms()
    have = _bal(db, pid)["spin"]
    n = (now_ms() - last) // step                                    # spins earned since the last grant
    give = max(0, min(n, int(sp["max"]) - have))
    if give:
        pbl.award_points(db, pid, "spin", give, "refill", f"spin:refill:{last}")
        last = now_ms()
    return {"next_at": None if have + give >= int(sp["max"]) else last + step}


def pay(c: dict, reels: list[str], bet: int) -> list[tuple[str, int, str]]:
    """What a draw pays: [(reward kind, amount, paytable row id)] by the paytable (owner 12-03: no random gold)."""
    return _paytable(c, reels, bet)                                  # gold and prizes as the paytable lists them


def _gives(r: dict, k: int, bet: int) -> list[tuple[str, int, str]]:
    """Every reward of a row that hit: k = cells counted ("each"), else 1; times_bet ones x bet (owner 12-03: B)."""
    return [(x["reward"], int(x["amount"]) * k * (bet if x.get("times_bet", True) else 1), r["id"]) for x in r["rewards"]]


def _paytable(c: dict, reels: list[str], bet: int) -> list[tuple[str, int, str]]:
    """The paytable rows a draw hits: three alike pay alone; else two / each."""
    rows = [r for r in c["paytable"] if r.get("active", True)]
    out = []
    for r in rows:                                                   # three alike first: they pay alone
        if r["match"] == "three" and reels.count(r["symbol"]) == 3:
            out += _gives(r, 1, bet)                                 # every reward of the row
    if out:
        return out
    for r in rows:
        n = reels.count(r["symbol"])
        if (r["match"] == "two" and n == 2) or (r["match"] == "one" and n == 1):
            out += _gives(r, 1, bet)                                 # every reward of the row
    exact = {r["symbol"] for r in rows if r["id"] in {o[2] for o in out}}   # symbols already paid by an exact count
    for r in rows:                                                   # owner 12-03: multiples pay, singles are dropped
        n = reels.count(r["symbol"])
        if r["match"] == "each" and n and r["symbol"] not in exact:  # "each" only when no exact row of that symbol hit
            out += _gives(r, n, bet)                                 # x cells
    return out


def odds(c: dict) -> dict:
    """Exact odds from the reel weights (every combination enumerated): per symbol per reel, per paytable row, the chance
    that a spin pays anything, and the average reward per spin at bet 1 (the published table, Taiwan)."""
    syms = [s for s in c["symbols"] if s.get("active", True)]
    tot = [sum(int(s["weights"][i]) for s in syms) or 1 for i in range(3)]
    p = [{s["id"]: int(s["weights"][i]) / tot[i] for s in syms} for i in range(3)]
    row_p = {r["id"]: 0.0 for r in c["paytable"]}
    ev: dict[str, float] = {}
    hit = 0.0
    cnt: dict[tuple[str, str], float] = {}                           # (symbol, match) -> chance of that pattern (the page's 組合 menu)
    for combo in itertools.product(*[list(x) for x in p]):           # all symbol combinations
        pr = p[0][combo[0]] * p[1][combo[1]] * p[2][combo[2]]
        for sid in set(combo):                                       # this draw, each symbol in it
            n = combo.count(sid)                                     # how many of it (1-3)
            m = {3: "three", 2: "two", 1: "one"}[n]                  # exact count it makes
            cnt[(sid, m)] = cnt.get((sid, m), 0.0) + pr
            cnt[(sid, "each")] = cnt.get((sid, "each"), 0.0) + pr    # at least one of it
        paid = pay(c, list(combo), 1)
        if paid:
            hit += pr
        for rid in {x[2] for x in paid}:                             # each row once, however many rewards it gives
            row_p[rid] = row_p.get(rid, 0.0) + pr
        for kind, amt, rid in paid:                                  # every reward into its kind's average
            ev[kind] = ev.get(kind, 0.0) + pr * amt
    return {"cells": [{"id": s["id"], "p": [p[i][s["id"]] for i in range(3)]} for s in syms],
            "rows": [{"id": r["id"], "p": row_p.get(r["id"], 0.0)} for r in c["paytable"]],
            "hit": hit, "per_spin": ev,
            "combos": [{"symbol": s["id"], "match": m, "p": cnt.get((s["id"], m), 0.0)} for s in syms for m in ("three", "two", "one", "each")]}   # owner 12-03; the page lists only MATCHES


def state(db, pid) -> dict:
    c = cfg(db)
    r = _refill(db, pid, c)
    bal = _bal(db, pid)
    max_win = max([int(g[1]) for x in c["paytable"] if x["match"] == "three" and x.get("active", True)
                   for g in _gives(x, 1, 1) if g[0] == "coin"] or [0])   # the biggest gold of a three-alike row
    return {"balances": bal, "next_spin_at": r["next_at"], "max_spins": c["spins"]["max"], "max_win": max_win,
            "bets": [b["x"] for b in c["bets"] if bal["spin"] >= int(b.get("min_spins", 0))] or [c["bets"][0]["x"]],
            "symbols": [s["id"] for s in c["symbols"] if s.get("active", True)], "odds": odds(c)}


RATE = (("1s", 1, 3), ("1m", 60, 60))                                # at most 3 spins a second, 60 a minute, per player


def _rate(pid) -> None:
    """Per-player spin rate limit (Redis counters, fixed windows); every client (LINE, web, iOS, Android) goes through it."""
    r, now = get_redis(), now_ms() // 1000
    for name, win, most in RATE:
        k = f"slot:rate:{pid}:{name}:{now // win}"
        n = r.incr(k)
        if n == 1:
            r.expire(k, win + 1)
        if n > most:
            raise AppError(429, "slot.too_fast", "轉太快了，請稍等")


def spin(db, pid, bet: int, spin_id: str) -> dict:
    """One spin, server-authoritative: the client only says the bet and a fresh uuid. The server draws 3 symbols with
    secrets, then writes the cost (the draw recorded in its reason) and every payout in ONE ledger transaction (all or
    nothing: a crash never takes spins without paying). The same spin_id again returns the original draw and payouts
    from the ledger and writes nothing."""
    c = cfg(db)
    if bet not in [b["x"] for b in c["bets"]]:
        raise AppError(400, "slot.bad_bet", "沒有這個倍率")
    try:
        sid = str(uuid.UUID(spin_id))                                # canonical form: one key per spin
    except ValueError as e:
        raise AppError(400, "slot.bad_id", "spin_id 要是 uuid") from e
    _rate(pid)
    _refill(db, pid, c)
    b = next(x for x in c["bets"] if x["x"] == bet)
    if _bal(db, pid)["spin"] < int(b.get("min_spins", 0)):
        raise AppError(409, "slot.bet_locked", "轉數不夠開這個倍率")
    syms = [s for s in c["symbols"] if s.get("active", True)]
    n = pbl.slot_spins_since(db, pid, player.tester_since(db, pid) or 0) + 1   # her n-th spin (測試員: since ticked)
    fixed = next((x["reels"] for x in setting.for_player(db, "slot_fixed_spins", pid, None) or [] if x["n"] == n), None)   # 指定結果
    reels = list(fixed) if fixed else []                             # the fixed result, else the normal draw
    for i in range(0 if fixed else 3):                               # each reel its own weights
        pool = [s["id"] for s in syms for _ in range(int(s["weights"][i]))]
        reels.append(secrets.choice(pool))
    paid = pay(c, reels, bet)
    items = [("spin", -bet, f"spin x{bet} draw:{','.join(reels)}", f"spin:{sid}:cost")]
    items += [(kind, amt, f"slot {rid} {','.join(reels)} x{bet}", f"spin:{sid}:pay{i}") for i, (kind, amt, rid) in enumerate(paid) if amt]
    w = pbl.award_many(db, pid, items)                               # 409 when not enough spins; all or nothing
    rows = w["rows"]
    if w["duplicate"]:                                               # a retry: what was really drawn and paid
        reels = rows[0]["reason"].split("draw:")[1].split(",")
        paid = [(x["kind"], x["delta"], x["reason"].split(" ")[1]) for x in rows[1:]]
    return {"reels": reels, "rewards": [{"kind": k, "amount": a, "row": r} for k, a, r in paid], "balances": _bal(db, pid),
            "duplicate": w["duplicate"]}


# ---------- admin (拉霸機 page) ----------

def check_fixed(db, value) -> None:
    """指定結果 (setting slot_fixed_spins, owner 12-02): [{n, reels}], n = a distinct spin number >= 1, reels = exactly
    3 symbol ids of slot.json. A bad list is refused, never stored."""
    ids = {s["id"] for s in cfg(db)["symbols"]}                      # every symbol of the slot
    if not isinstance(value, list):
        raise AppError(400, "slot.bad_fixed", "指定結果要是清單")
    seen = set()
    for x in value:
        n, reels = (x or {}).get("n"), (x or {}).get("reels")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n in seen:
            raise AppError(400, "slot.bad_fixed", f"轉次要是不重複的正整數：{n}")
        if not isinstance(reels, list) or len(reels) != 3 or any(r not in ids for r in reels):
            raise AppError(400, "slot.bad_fixed", f"第 {n} 轉要剛好 3 個拉霸機裡有的符號")
        seen.add(n)


INT_MAX = 2**31 - 1                                                  # game.point_txn.delta is a 32-bit integer


def _int(v, lo: int, hi: int, what: str) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise AppError(400, "slot.bad_number", f"{what} 要是 {lo}–{hi} 的整數")
    return v


def _check(c: dict) -> None:
    """Reject anything that could break or abuse the slot: unknown keys, bad numbers, overflowing payouts."""
    if set(c) - {"symbols", "paytable", "spins", "bets"}:              # owner 12-03: no mode / random_coin
        raise AppError(400, "slot.keys", "有不認得的欄位")
    ids = [s.get("id") for s in c.get("symbols", [])]
    if not ids or len(set(ids)) != len(ids) or not all(isinstance(i, str) and i.isidentifier() for i in ids):
        raise AppError(400, "slot.symbols", "符號 id 要有、英數底線、不可重複")
    for s in c["symbols"]:
        if len(s.get("weights", [])) != 3:
            raise AppError(400, "slot.weights", f"{s['id']} 要有 3 個權重")
        for w in s["weights"]:
            _int(w, 0, 10_000, f"{s['id']} 的權重")
    for i in range(3):
        if not sum(s["weights"][i] for s in c["symbols"] if s.get("active", True)):
            raise AppError(400, "slot.weights", f"第 {i + 1} 輪的權重總和不能是 0")
    bets = [b.get("x") for b in c.get("bets", [])]
    if not bets or len(set(bets)) != len(bets):
        raise AppError(400, "slot.bets", "倍率要有、不可重複")
    for b in c["bets"]:
        _int(b["x"], 1, 1000, "倍率"); _int(b.get("min_spins", 0), 0, 1_000_000, "開放所需轉數")
    top = max(bets) * 3                                              # most cells × the biggest bet
    rids = [r.get("id") for r in c.get("paytable", [])]
    if len(set(rids)) != len(rids):
        raise AppError(400, "slot.rows", "賠率表代碼不可重複")
    for r in c.get("paytable", []):
        if set(r) - {"id", "match", "symbol", "rewards", "active"}:  # owner 12-03: rewards list only
            raise AppError(400, "slot.row", f"賠率表 {r.get('id')}：有不認得的欄位")
        if r.get("match") not in MATCHES or r.get("symbol") not in ids or not r.get("rewards"):
            raise AppError(400, "slot.row", f"賠率表 {r.get('id')}：match、symbol 不對，或沒有獎勵")
        for x in r["rewards"]:
            if x.get("reward") not in KINDS or set(x) - {"reward", "amount", "times_bet"}:
                raise AppError(400, "slot.row", f"賠率表 {r.get('id')}：獎勵種類不對")
            _int(x.get("amount"), 0, INT_MAX // top, f"賠率表 {r.get('id')} 的數量（乘上最大倍率不可溢位）")
    sp = c.get("spins") or {}
    _int(sp.get("initial"), 0, 1_000_000, "初始轉數"); _int(sp.get("per_hour"), 1, 3600, "每小時補"); _int(sp.get("max"), 1, 1_000_000, "轉數上限")


def admin_view(db) -> dict:
    c = cfg(db)
    return {"data": c, "odds": odds(c), "kinds": KINDS, "matches": MATCHES}


def preview(c: dict) -> dict:
    """Odds of a draft setup typed on the 拉霸機 page (owner 12-03: edit weights, see the odds at once); nothing saved."""
    _check(c)                                                        # same checks as 儲存: bad numbers never reach odds()
    return odds(c)                                                   # the one exact calculation the page already uses


def save(db, data: dict, who: str = "") -> dict:
    """Save the whole slot setup (checked first): the repo file, then the DB copy; who saved it goes into the note."""
    _check(data)
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    setting.put(db, KEY, data, f"拉霸機（global/slot.json）：符號、賠率表、轉數、倍率。最後儲存：{who or '?'}，{now_ms()}")
    return admin_view(db)


def import_file(db, who: str = "") -> dict:
    return save(db, json.loads(FILE.read_text(encoding="utf-8")), who)


# ---------- the player module's view of the slot (owner 11-29: track everything the player does) ----------

def player_state(db, p) -> dict:
    """GET /player/slot: the state; a refill is logged when one happened."""
    before = _bal(db, p.id)["spin"]
    st = state(db, p.id)
    got = st["balances"]["spin"] - before
    if got > 0:
        player.record(db, p, [{"kind": "slot_refill", "detail": {"spins": got, "now": st["balances"]["spin"]}}])
    return st


def player_spin(db, p, bet: int, spin_id: str, client: dict) -> dict:
    """POST /player/slot/spin: one spin, and one player log row for it (spin id, bet, draw, payouts, balances after,
    retry or not, the client) — refused spins are logged too, with the reason."""
    try:
        r = spin(db, p.id, bet, spin_id)
    except AppError as e:
        player.record(db, p, [{"kind": "slot_refused", "detail": {"spin_id": spin_id[:40], "bet": bet, "code": e.code, **client}}])
        raise
    player.record(db, p, [{"kind": "slot_spin", "detail": {"spin_id": spin_id, "bet": bet, "reels": r["reels"], "rewards": r["rewards"],
                                                           "balances": r["balances"], "retry": r["duplicate"], **client}}])
    return r


def stats(db, player_id) -> dict:
    """One player's slot totals from the ledger (the source of truth): spins made, spins used, payouts by kind, first/last."""
    return pbl.slot_totals(db, player_id)
