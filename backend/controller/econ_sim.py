"""經濟模擬 (owner 12-01): before the wages are set, play each scenario (setting econ_scenarios) for `days` days,
`runs` times, with the game's own numbers (slot config + slot.pay, battle_rewards, raid_rules, the era's mission fees
and maids) and the wages typed on the page. Pure computation: reads settings / era.json, never writes.
One day of one player, in this order: at each visit 領取 what was won since the last visit, then spins (refilled per_hour,
at most spins.max held) -> 3 swords = sorties (fee from the wallet, won with the scenario's win rate; coins and bundles as
battle_rewards, waiting for 領取) -> 3 keys = raids (coins by raid_rules.formula from the scenario's victim wallet, straight
into the wallet) -> robbed (the scenario's times per week, raid_rules.formula on her wallet; owner 12-02: the wallet is
the vault) -> hires / classes on their day -> wages for every maid; unpaid unpaid_days_to_leave days in a row and she leaves."""
import random                                                        # seeded runs

from controller import era as era_c, raid, setting, slot             # era.json, the raid formula, settings, the slot's pay()
from helper.errors import AppError                                   # 400
from model.econ_run import EconRun, EconRunRepo                      # saved runs (0041)

DAY_H = 24                                                           # hours in a day (refill)


def run(db, wages: dict, unpaid_days: int, win_rates: list[float], days: int, runs: int, era: str, slot_mode: str | None = None) -> dict:
    """slot_mode: None = as the slot is set now; "paytable" / "random" = try the other mode. {results: [{scenario, win_rate, days: [{wallet {mean,p10,p90}, maids}], totals {...}}]}."""
    if not 1 <= days <= 365 or not 1 <= runs <= 1000 or not win_rates:
        raise AppError(400, "econ.bad_input", "天數 1–365、次數 1–1000、至少一個勝率")
    c, rw, rr = slot.cfg(db), setting.get(db, "battle_rewards"), setting.get(db, "raid_rules")
    if slot_mode:
        c = {**c, "mode": slot_mode}                                 # only for this run
    tr = setting.get(db, "training_rules", None) or {}
    d = era_c.get_data(db, era) or {}
    fees = [int(e["mission_fee"]) for s in d.get("sites") or [] for e in s.get("events") or [] if e.get("mission_fee")]
    if not fees:
        raise AppError(409, "econ.no_fees", "這個時代的事件沒有任務經費")
    syms = [s for s in c["symbols"] if s.get("active", True)]
    pools = [[s["id"] for s in syms for _ in range(int(s["weights"][i]))] for i in range(3)]   # as slot.spin draws
    out = []
    for sc in setting.get(db, "econ_scenarios"):
        for wr in win_rates:
            sims = [_one(random.Random(i * 7919 + 1), sc, wr, days, c, pools, rw, rr, tr, fees, wages, unpaid_days) for i in range(runs)]
            out.append({"scenario": sc["id"], "name": sc["name"], "win_rate": wr, "days": _bands(sims, days),
                        "totals": {k: sum(s["tot"][k] for s in sims) / runs / days for k in sims[0]["tot"]},
                        "left": sum(s["left"] for s in sims) / runs})
    return {"results": out}


def _one(rnd, sc, wr, days, c, pools, rw, rr, tr, fees, wages, unpaid_days) -> dict:
    """One player, `days` days."""
    sp = c["spins"]
    spins, wallet, pending = int(sp["initial"]), 0, 0                # a new player: the first spins, no coins; pending = won, not collected yet
    maids = [{"lv": int(lv), "unpaid": 0} for lv, n in (sc.get("maids") or {}).items() for _ in range(int(n))]
    tot = {k: 0.0 for k in ("slot", "battle", "raid", "robbed", "fee", "wage", "training")}
    points = {"sortie": 0, "raid": 0}
    left, line = 0, []
    visits = max(0, int(sc.get("visits") or 0))
    bet = int(sc.get("bet") or 1)
    for day in range(1, days + 1):
        away = any(a <= day <= b for a, b in sc.get("away") or [])
        for v in range(0 if away else visits):
            wallet += pending; pending = 0                           # 領取 first: what ended since the last visit (owner 12-02)
            spins = min(int(sp["max"]), spins + int(sp["per_hour"] * DAY_H / max(1, visits)))   # refilled since the last visit
            while spins >= bet:                                      # she spins all she has at a visit
                spins -= bet
                reels = [rnd.choice(p) for p in pools]
                for kind, amt, _ in slot.pay(c, reels, bet):
                    if kind == "coin":
                        wallet += amt; tot["slot"] += amt
                    elif kind == "spin":
                        spins += amt
                    elif kind in points:
                        points[kind] += amt
            while points["sortie"] and maids:                        # each attack: one fight
                fee = rnd.choice(fees)
                if wallet < fee:
                    break                                            # kept for later
                points["sortie"] -= 1
                wallet -= fee; tot["fee"] += fee
                won = rnd.random() < wr
                coins = int(fee * float(rw["win" if won else "lose"]["coin_x"])) + (_bundles(rnd, rw, fee) if won else 0)
                pending += coins; tot["battle"] += coins                 # waits for 領取 at the next visit
            while points["raid"] and maids:
                points["raid"] -= 1
                n = raid.take(rr, _stats(sc), int(sc.get("victim_vault") or 0))   # the scenario's victim wallet
                wallet += n; tot["raid"] += n                        # a raid's coins go straight into the wallet
        for _ in range(_poisson(rnd, float(sc.get("robbed_per_week") or 0) / 7)):
            loss = raid.take(rr, _stats(sc), wallet)               # owner 12-02: the wallet is the vault
            wallet -= loss; tot["robbed"] += loss
        for h in sc.get("hires") or []:
            if h["day"] == day:
                maids.append({"lv": int(h["level"]), "unpaid": 0})
        for t_ in sc.get("trains") or []:
            if t_["day"] == day:
                for m in [m for m in maids if m["lv"] == int(t_["from"])][: int(t_.get("count") or 1)]:
                    fee = int(((tr.get("levels") or {}).get(str(m["lv"])) or {}).get("fee") or 0)
                    if wallet >= fee:
                        wallet -= fee; tot["training"] += fee; m["lv"] += 1
        for m in list(maids):                                        # wages, every maid, every day
            w = int(wages.get(str(m["lv"])) or 0)
            if wallet >= w:
                wallet -= w; tot["wage"] += w; m["unpaid"] = 0
            else:
                m["unpaid"] += 1
                if unpaid_days and m["unpaid"] >= unpaid_days:
                    maids.remove(m); left += 1
        line.append((wallet + pending, len(maids)))
    return {"line": line, "tot": tot, "left": left}


def _stats(sc: dict) -> dict:
    """The scenario's raider stats as {stat: {value, max}} for raid.take (no max in a scenario: the value)."""
    return {k: {"value": v, "max": None} for k, v in (sc.get("raider_stats") or {}).items()}


def _bundles(rnd, rw, fee: int) -> int:
    """The coins of the bundles a winner opens (pick of the shuffled tiers, each item by weight); gems / eggs: 0 coins."""
    b = rw["bundles"]
    tiers = list(b["tiers"]); rnd.shuffle(tiers)
    coins = 0
    for tier in tiers[: int(b["pick"])]:
        items = b["items"][tier]
        it = rnd.choices(items, [i.get("weight", 1) for i in items])[0]
        if it["kind"] == "coin_x":
            coins += int(fee * float(it["amount"]))
    return coins


def _poisson(rnd, lam: float) -> int:
    """How many raids on her today (lam a day)."""
    n, p, l = 0, 1.0, pow(2.718281828459045, -lam)
    while True:
        p *= rnd.random()
        if p < l:
            return n
        n += 1


def _bands(sims: list, days: int) -> list[dict]:
    """Per day: mean, 10th and 90th percentile of coins (wallet + not collected yet); mean maids."""
    out = []
    for i in range(days):
        v = sorted(s["line"][i][0] for s in sims)
        q = lambda f: v[min(len(v) - 1, int(f * len(v)))]            # noqa: E731
        out.append({"mean": sum(v) / len(v), "p10": q(0.1), "p90": q(0.9), "maids": sum(s["line"][i][1] for s in sims) / len(sims)})
    return out


def save(db, name: str, params: dict, results: dict) -> dict:
    """Store one run as it was (owner 12-01): the scenarios copied in, so later edits never change an old run."""
    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise AppError(400, "econ.bad_name", "名稱要 1–100 字")
    p = {**params, "scenarios": setting.get(db, "econ_scenarios")}   # the scenarios that produced these results
    r = EconRunRepo(db).add(EconRun(name=name, params=p, results=results))
    return _row(r)


def saved(db, limit: int = 100) -> list[dict]:
    """The list: name, time and every parameter (no scenarios, no results: the list stays small)."""
    return [_row(r) for r in EconRunRepo(db).list(limit)]


def one(db, run_id) -> dict:
    """One saved run with its parameters and results (the page loads them back)."""
    r = EconRunRepo(db).get(run_id)
    if r is None:
        raise AppError(404, "econ.not_found", "沒有這筆模擬")
    return {**_row(r), "params": r.params, "results": r.results}    # with the scenarios of that time


def remove(db, run_id) -> dict:
    """Delete one saved run (owner 12-01)."""
    repo = EconRunRepo(db)
    r = repo.get(run_id)
    if r is None:
        raise AppError(404, "econ.not_found", "沒有這筆模擬")
    repo.delete(r)
    return {"deleted": str(run_id)}


def _row(r: EconRun) -> dict:
    return {"id": str(r.id), "name": r.name, "created_at": r.created_at,
            "params": {k: v for k, v in (r.params or {}).items() if k != "scenarios"}}   # wages, unpaid days, rates, days, runs, mode
