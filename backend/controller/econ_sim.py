"""經濟模擬 v2 (owner 12-03, plan C): a crowd of players (econ_scenarios by `share`) plays hour by hour as
doc/game_flow_20261203.md says, with the game's own functions: slot.pay, battle.simulate / after / _rewards,
raid.take. Raids rob other players of the crowd. Reads settings and era.json only, never writes.
Result per scenario: wallet by day, coins and gems in / out, and the coins one minute of fighting brings (C);
one gem buys 1 / skip_gems_per_min minutes, so 1 gem ≈ C / skip_gems_per_min coins.
Differences from the game: every era starter can be drawn (the game needs her approved picture); a new player has her
starting maids at once (the game: at her first letter)."""
import math                                                          # started hours (training skip)
import random                                                        # seeded runs

from controller import battle, era as era_c, fees, maid_life, maid_state, npc_stats, player_level, raid, setting, shop, slot   # stamina regen (12-05); the game's own rules; NPC stats by rule; 玩家等級; 商城
from helper import formula                                           # wage / bonus formulas (owner 12-05)
from helper.errors import AppError                                   # 4xx
from model.econ_run import EconRun, EconRunRepo                      # saved runs (0041)

STATS = battle.STATS                                                 # strength, intelligence, endurance, stamina
NPC = {"id": "npc", "name": {k: "NPC" for k in ("en", "ja", "zh_tw", "zh_cn")}, "visits": 0, "bet": 1, "gem_skip": 0}   # NPC players: npc_rules acts for them, no gem skips
TOT = ("slot", "battle", "fee", "raid", "robbed", "wage", "training", "gem_in", "gem_out")   # per player, whole run
KEYS = ("battle_rules", "battle_rewards", "attack_rules", "raid_rules", "level_stat_ranges", "stamina_max",
        "stamina_regen", "maid_wage", "maid_bonus", "training_rules", "starting_maids", "events_per_day", "activity_rules", "npc_stat_rules", "offer_rules", "npc_rules", "player_level_rules")   # every setting the game reads for these steps


def run(db, wages: dict, unpaid_days: int, days: int, runs: int, era: str, players: int, events_per_day: int | None = None,
        npcs: int = 0) -> dict:
    """runs x (a crowd of `players` + `npcs` NPC players, days x 24 hours). events_per_day: tried on the page (None = the
    setting); never saved. {unset: [settings with no value], results: [per scenario + NPC], npc_days: [gap a day]}."""
    if not 1 <= days <= 365 or not 1 <= runs <= 100 or not 2 <= players <= 500:
        raise AppError(400, "econ.bad_input", "天數 1–365、次數 1–100、人數 2–500")
    g, scs = _game(db, era), setting.get(db, "econ_scenarios")
    if events_per_day is not None:
        g["events_per_day"] = events_per_day                         # only for this run
    if sum(float(sc.get("share") or 0) for sc in scs) <= 0:
        raise AppError(409, "econ.no_share", "econ_scenarios 每個情境的 share 都是 0")
    done, all_bots, all_gaps = {sc["id"]: [] for sc in scs}, [], []  # every simulated player, by scenario; NPCs; gaps per run
    for i in range(runs):
        rnd = random.Random(i * 7919 + 1)                            # the same inputs always give the same result
        people, bots, gaps = _one(rnd, _rolled(rnd, g), scs, days, players, npcs, wages, unpaid_days)   # stats by rule (12-03)
        for p in people:
            done[p["sc"]["id"]].append(p)
        all_bots += bots; all_gaps.append(gaps)
    res = [_summary(sc, done[sc["id"]], days, g) for sc in scs if done[sc["id"]]]
    if all_bots:
        res.append(_summary(NPC, all_bots, days, g))                 # owner 12-03: the NPC row
    npc_days = [{"ahead_pct": (sum(v) / len(v)) if (v := [x[d]["ahead_pct"] for x in all_gaps if x[d]["ahead_pct"] is not None]) else None,
                 "paused": sum(x[d]["paused"] for x in all_gaps) / len(all_gaps)} for d in range(len(all_gaps[0]))] if all_gaps and all_gaps[0] else []
    return {"unset": g["unset"], "results": res, "npc_days": npc_days, "fee_overrides": g["fee_overrides"]}   # npc_days: mean gap %, share of runs paused, a day


def _one(rnd, g: dict, scs: list, days: int, players: int, npcs: int, wages: dict, unpaid_days: int) -> tuple:
    """One run (owner 12-03): NPCs play head_start_days alone, then people join; each day pause / resume is checked;
    a paused NPC does nothing (no actions, no wages). -> (people, NPCs, [{ahead_pct, paused} a day])."""
    rr = g["npc_rules"] or {}
    H0 = int(rr.get("head_start_days") or 0) * 24 if npcs else 0    # hours the NPCs play first
    bots = [_player(rnd, NPC, g, join=0, coin=int(rr.get("start_coins") or 0)) for _ in range(npcs)]
    people = [_player(rnd, rnd.choices(scs, [float(s.get("share") or 0) for s in scs])[0], g, join=H0) for _ in range(players)]
    everyone, paused, gaps = people + bots, False, []                # people and NPCs rob / fight each other
    for h in range(H0 + days * 24):
        if h == H0:
            _reset(bots)                                             # totals count from the day people join
        if bots and h >= H0 and (h - H0) % 24 == 0:
            paused = _pause(rr, bots, people, paused, gaps)          # once a day
        if not paused:
            for b in bots:
                for _ in range(_ticks(h, rr)):
                    _npc_tick(rnd, h, b, everyone, g, rr)
        now = people if h >= H0 else []
        _hour(rnd, h, now, g, wages, unpaid_days, everyone=everyone, H0=H0, payers=now + ([] if paused else bots))
        if h >= H0 and h % 24 == 23:
            for b in bots:
                b["line"].append(_line(b)); b["lvl"].append(_lv(b, g))   # end of day, as people
    return people, bots, gaps


def _reset(bots: list) -> None:
    """The NPCs' totals start again when people join: the head start is not counted in the NPC row."""
    for b in bots:
        b["tot0"] = {k: b["tot0"].get(k, 0) + b["tot"][k] for k in TOT}   # 玩家等級 keeps the head start (a level is never lost)
        b["tot"] = {k: 0 for k in TOT}
        b.update(fights=0, fight_min=0.0, lost_fee=0, left=0, ev_fights=0, ev_lost=0)


def _pause(rr: dict, bots: list, people: list, paused: bool, gaps: list) -> bool:
    """NPCs ahead of people by pause_ahead_pct % or more: paused; back at resume_ahead_pct % or less: resumed."""
    pz = rr.get("pause")
    if not pz or not people:
        return False                                                 # no pause set: always playing
    f = (lambda p: sum(m["lv"] for m in p["maids"]) / max(1, len(p["maids"]))) if pz["measure"] == "maid_level" \
        else (lambda p: p["coin"])                                   # each player's mean maid level, or coins
    real, npc = sum(map(f, people)) / len(people), sum(map(f, bots)) / len(bots)
    ahead = (npc - real) / real * 100 if real else None              # people at 0: cannot compare, state kept
    if ahead is not None:
        paused = ahead >= float(pz["pause_ahead_pct"]) or (paused and ahead > float(pz["resume_ahead_pct"]))
    gaps.append({"ahead_pct": ahead, "paused": paused})
    return paused


def _line(p: dict) -> tuple:
    """End of a day: wallet + not claimed, maids."""
    return (p["coin"] + sum(x["coin"] for x in p["pending"]), len(p["maids"]))


def _game(db, era: str) -> dict:
    """Every number and list the steps read, once: settings (KEYS), slot, the era's events / starters / maids / rifts."""
    c = slot.cfg(db)                                                 # the slot as the game reads it
    d = era_c.get_data(db, era) or {}
    u = d.get("universe") or {}
    with_stats = lambda part: [x for x in (u.get(part) or {}).get("list") or [] if x.get("stats")]   # noqa: E731
    g = {k: setting.get(db, k, None) for k in KEYS}                  # None = not set in the DB
    from controller import era_review                                # the by-era rule keys (templates/era/rules.json)
    g.update({k: setting.for_era(db, k, era, None, None) for k in era_review.rule_keys()})   # owner 12-05: this era's rules, else shared
    g["unset"] = [k for k in KEYS if g[k] in (None, {}, [])] + [     # shown on the page: why numbers may be 0
        f"{k}.{f}" for k, f in (("raid_rules", "formula"), ("battle_rules", "stat_formula")) if g[k] and not g[k].get(f)]
    ov = (setting.get(db, "econ_fee_overrides", None) or {}).get(era) or {}   # owner 12-03: SIM-only fees (never era.json)
    evs = [e for s in d.get("sites") or [] for e in s.get("events") or []]
    events = [{**e, "mission_fee": ov[e["id"]]} if e.get("id") in ov else e for e in evs]   # SIM fee first, else era.json
    events = [e for e in events if e.get("mission_fee")]
    syms = [s for s in c["symbols"] if s.get("active", True)]
    g["fee_overrides"] = sum(1 for e in evs if e.get("id") in ov)   # how many events use a SIM fee (shown on the page)
    g.update(slot=c, events=events, starters=with_stats("starter"), hires=with_stats("maid"), rifts=with_stats("rift"),
             pools=[[s["id"] for s in syms for _ in range(int(s["weights"][i]))] for i in range(3)])   # as slot.spin draws
    g["all"] = {k: get(u) for k, get in npc_stats.KINDS.items()}     # by rule: incl. those without stats
    g["n_events"] = sum(len(s.get("events") or []) for s in d.get("sites") or [])   # every event (the offer X)
    g["shop"] = {i["id"]: i for i in shop.items(db) if i.get("active") and i.get("prices")}   # 寶石包 on sale for real money (owner 12-04)
    rule_st = (g["npc_stat_rules"] or {}).get("starter") == "rule"   # starters by rule need no era.json stats
    if not events or not (g["all"]["starter"] if rule_st else g["starters"]) or not g["battle_rules"] or not g["battle_rewards"] or not g["raid_rules"]:
        raise AppError(409, "econ.not_ready", "這個時代缺任務經費或起始女僕，或對戰、獎勵、Raid 設定是空的")
    return g


def _rolled(rnd, g: dict) -> dict:
    """npc_stat_rules "rule" kinds: each character's stats drawn once for this run by npc_stats.roll at her level; else era.json."""
    sr, out = g["npc_stat_rules"] or {}, dict(g)                     # shallow copy: g stays as read (the next run draws again)
    out["figs"] = [x for x in g["all"]["fig"] if x.get("stats")]     # fig-maids (era.json); hires stay reg-maids (era.json)
    for key, kind in (("rifts", "rift"), ("figs", "fig"), ("starters", "starter")):
        if sr.get(kind) == "rule":
            out[key] = [{**x, "stats": npc_stats.roll(rnd, g["level_stat_ranges"], float(g["stamina_max"] or 0),
                                                      int(x.get("level") or 1))} for x in g["all"][kind]]   # starters: no level = 1
    return out


def _maid(m: dict) -> dict:
    """A copy of an era.json maid as the game copies her (level, four stats), with her own clocks (hours)."""
    return {"lv": int(m.get("level") or 1), "s": {k: float(m["stats"][k]) for k in STATS}, "at": 0, "class_until": None, "unpaid": 0}


def _player(rnd, sc: dict, g: dict, join: int = 0, coin: int = 0) -> dict:
    """A new player at hour `join`: the first spins, `coin` coins (NPCs: start_coins), no gems; her starting maids (doc 1.3)."""
    n = int(g["starting_maids"] or 0)
    maids = [_maid(m) for m in rnd.sample(g["starters"], min(n, len(g["starters"])))]
    return {"sc": sc, "join": join, "spins": int(g["slot"]["spins"]["initial"]), "last": join, "coin": coin, "gem": 0, "sortie": 0, "raid": 0,
            "maids": maids, "pending": [], "battle_end": 0, "raid_end": 0, "robbed_at": None, "line": [],
            "tot": {k: 0 for k in TOT}, "fights": 0, "fight_min": 0.0, "lost_fee": 0, "left": 0,
            "skip": rnd.random() < float(sc.get("gem_skip") or 0),   # owner 12-03: share of this type who skip with gems
            "deck": [], "todo": [], "carry": [], "ev_fights": 0, "ev_lost": 0,   # unseen events / today's / lost twice
            "cnt": {}, "tot0": {}, "bought": 0, "lvl": []}             # 玩家等級: counts, totals before a reset, gems bought, level a day


def _top(g: dict, m: dict, k: str) -> float:
    """Her max of stat k at her level: level_stat_ranges, stamina_max for stamina (as maid_life.offer_view)."""
    r = (g["level_stat_ranges"] or {}).get("stats") or {}
    return float(r[k][str(m["lv"])][1]) if k in r and str(m["lv"]) in r[k] else float(g["stamina_max"] or 0)


def _now(g: dict, m: dict, h: float) -> dict:
    """Her four stats now as {stat: {value, max}}: stamina back by stamina_regen since her last fight (maid_state, the same function)."""
    st = {k: {"value": m["s"][k], "max": _top(g, m, k)} for k in STATS}
    st["stamina"]["value"] = min(st["stamina"]["max"], maid_state.regen_value(g["stamina_regen"], st["stamina"]["max"], m["s"]["stamina"],
                                                                               m["lv"], (h - m["at"]) * 3_600_000))   # owner 12-05
    return st


def _hour(rnd, h: int, crowd: list, g: dict, wages: dict, unpaid_days: int, everyone: list | None = None, H0: int = 0,
          payers: list | None = None) -> None:
    """One hour of the crowd: at 00:00 the daily job (wages of `payers`), then every player whose visit is this hour plays.
    everyone: who can be fought / robbed (people + NPCs); H0: the hour people joined (their day 1)."""
    day, everyone = (h - H0) // 24 + 1, crowd if everyone is None else everyone
    if h % 24 == 0 and h:
        _wages(crowd if payers is None else payers, wages, unpaid_days, g)   # worker/daily.py at 00:05: before the day's visits
    for p in crowd:
        sc, v = p["sc"], int(p["sc"].get("visits") or 0)
        away = any(a <= day <= b for a, b in sc.get("away") or [])   # the scenario's days off
        if v and not away and h % 24 in {24 * i // v for i in range(v)}:   # visits spread over the day
            _visit(rnd, h, p, everyone, g)
        if h % 24 == 23:
            p["line"].append(_line(p)); p["lvl"].append(_lv(p, g))   # end of day: wallet + not claimed; her level


def _visit(rnd, h: int, p: dict, crowd: list, g: dict) -> None:
    """One visit, in the order of doc 5: claim, spin all, fights, a raid, classes."""
    _c(p, "visit")
    _claim(h, p, g)
    v = int(p["sc"].get("visits") or 0)
    if v and h % 24 == min(24 * i // v for i in range(v)):           # her first visit of the day
        _today(rnd, p, g)
        _buy(p, g)                                                   # owner 12-04: her 寶石包 for the day
    _spin(rnd, h, p, g)
    _fights(rnd, h, p, crowd, g)
    _raid(rnd, h, p, crowd, g)
    _classes(rnd, h, p, g)


def _claim(h: int, p: dict, g: dict) -> None:
    """領取 + open the bundles of what has ended (people at each visit; NPCs at npc._look)."""
    now = h * 60                                                     # minutes
    claim = (g["battle_rules"] or {}).get("claim_minutes")            # unset: never expires
    for x in [x for x in p["pending"] if x["end"] <= now]:           # 領取 + open the bundles of what has ended
        p["pending"].remove(x)
        if claim and now > x["end"] + float(claim):
            continue                                                 # too late: gone (battle.py 410)
        p["coin"] += x["coin"]; p["gem"] += x["gem"]
        p["tot"]["battle"] += x["coin"]; p["tot"]["gem_in"] += x["gem"]
        _c(p, "claim")


def _spin(rnd, h: int, p: dict, g: dict, times: int | None = None) -> None:
    """Refill by time, then spin: people spin all they have; an NPC `times` spins (npc._spin: 1, the lowest bet)."""
    sp, bet = g["slot"]["spins"], int(p["sc"].get("bet") or 1)
    if p["spins"] < int(sp["max"]):                                  # lazy refill, never above max (slot.py:43-44)
        p["spins"] = min(int(sp["max"]), p["spins"] + int(float(sp["per_hour"]) * (h - p["last"])))
    p["last"] = h
    n = 0
    while p["spins"] >= bet and (times is None or n < times):        # she spins all she has (an NPC: times)
        p["spins"] -= bet; n += 1; _c(p, "spin")
        for kind, amt, _ in slot.pay(g["slot"], [rnd.choice(x) for x in g["pools"]], bet):
            if kind == "coin":
                p["coin"] += amt; p["tot"]["slot"] += amt
            elif kind in ("spin", "sortie", "raid"):
                p[kind + ("s" if kind == "spin" else "")] += amt     # spins / sortie / raid counts
                _c(p, "prize_tokens", amt)


def _npc_tick(rnd, h: int, p: dict, crowd: list, g: dict, rr: dict) -> None:
    """One npc.tick for one NPC (npc.py:29-46): look (claim) first, then each action by its chance in npc_rules.p."""
    _claim(h, p, g)                                                  # npc._look: ended fights credited
    _classes(rnd, h, p, g)                                           # classes that ended: one level up (her scenario has no plans)
    pr = rr.get("p") or {}
    if rnd.random() < float(pr.get("spin") or 0):
        _spin(rnd, h, p, g, times=1)                                 # npc._spin: one spin, the lowest bet
    if rnd.random() < float(pr.get("hire") or 0):
        _npc_hire(rnd, h, p, g, rr)                                  # 3b: open offers, each taken by p_accept
    if rnd.random() < float(pr.get("train") or 0):
        _npc_train(rnd, h, p, g)                                     # 3b: a random free maid to class
    if rnd.random() < float(pr.get("sortie") or 0):
        _fights(rnd, h, p, crowd, g, npc=True)                       # one sortie: a random event, never an Attack
        _offer(rnd, h, p, g)                                         # a first win may bring an offer (maid_life.offer_after_win)
    if rnd.random() < float(pr.get("raid") or 0):
        _raid(rnd, h, p, crowd, g)                                   # the same step as people


def _offer(rnd, h: int, p: dict, g: dict) -> None:
    """maid_life.offer_after_win (maid_life.py:65-89): only a first win of an event; every X-th such win is a draw for a
    remaining fig-maid, else this event's reg-maid. Pictures are taken as approved (every maid is, before an era goes live)."""
    e, won = p.pop("last_win", (None, False))
    hours = (g["offer_rules"] or {}).get("hours")
    if not won or not hours or e["id"] in p.setdefault("won", set()):
        return                                                       # lost / offer_rules not set / won before
    p["won"].add(e["id"]); got = p.setdefault("picked", set())       # offered before or held
    _c(p, "first_win")
    figs, regs = g["figs"], g["hires"]
    x = int(len(figs) / max(1, len(figs) + len(regs)) * g["n_events"])   # the owner's X
    rem_f = [f for f in figs if f["id"] not in got]; rem_r = [m for m in regs if m["id"] not in got]
    if x and len(p["won"]) % x == 0 and rem_f and rnd.random() < len(rem_f) / (len(rem_f) + len(rem_r)):
        m = rnd.choice(rem_f)                                        # a remaining fig-maid
    else:
        m = next((r for r in rem_r if r.get("event_id") == e["id"]), None)   # this event's reg-maid
    if m:
        got.add(m["id"]); p.setdefault("offers", []).append({"m": m, "until": h + float(hours)}); _c(p, "offer")


def _npc_hire(rnd, h: int, p: dict, g: dict, rr: dict) -> None:
    """npc._hire: each offer not expired is taken by p_accept, else declined."""
    for o in [o for o in p.pop("offers", []) if o["until"] > h]:
        if rnd.random() < float(rr.get("p_accept") or 0):
            p["maids"].append(_maid(o["m"])); _c(p, "hire")          # era.json stats, or drawn by rule


def _npc_train(rnd, h: int, p: dict, g: dict) -> None:
    """npc._train -> maid_life.train: a random free maid, a random stat with classes left at her level, pays the fee;
    in class `hours`, then the stat gains points (_classes). Owner 12-05: no level up."""
    if not p["maids"]:
        return
    m = rnd.choice(p["maids"])
    if m["class_until"] is None:
        _start_class(rnd, h, p, g, m, False)


def _start_class(rnd, h: int, p: dict, g: dict, m: dict, skip: bool) -> bool:
    """One class for maid m (maid_life.class_plan): a random stat with classes left at her level; paid; True = started."""
    tr = g["training_rules"] or {}
    done = m.setdefault("classes", {})                               # {"lv:stat": classes taken}
    ok = [(s, pl) for s in maid_life.TRAINABLE if (pl := maid_life.class_plan(tr, m["lv"], done.get(f"{m['lv']}:{s}", 0)))]
    if not ok:
        return False
    stat, (fee, hours) = rnd.choice(ok)
    if p["coin"] < fee:
        return False
    p["coin"] -= fee; p["tot"]["training"] += fee; _c(p, "train")
    done[f"{m['lv']}:{stat}"] = done.get(f"{m['lv']}:{stat}", 0) + 1
    m["class_stat"], m["class_until"] = stat, h + hours
    gph = tr.get("gems_per_hour")
    gems = math.ceil(hours) * int(gph or 0)                          # train_skip (unset: no skip)
    if skip and gph is not None and p["gem"] >= gems:
        p["gem"] -= gems; p["tot"]["gem_out"] += gems; m["class_until"] = h; _c(p, "skip")   # ends now: points at the next visit
    return True


def _ticks(h: int, rr: dict) -> int:
    """npc.tick rounds in hour h: 60 / tick_minutes (worker/npc.py; 5 when unset), spread evenly over the hours."""
    n = 60 / float(rr.get("tick_minutes") or 5)
    return int((h + 1) * n) - int(h * n)


def _today(rnd, p: dict, g: dict) -> None:
    """First visit of a day: events_per_day new events she has not seen (all eras' events done -> a new shuffled
    deck, owner 12-03) plus the ones lost twice yesterday; each lost event is tried once more the same day."""
    p["todo"] = [{"e": e, "again": True} for e in p["carry"]]; p["carry"] = []
    for _ in range(int(g["events_per_day"] or 0)):
        if not p["deck"]:
            p["deck"] = rnd.sample(g["events"], len(g["events"]))     # every event once before any repeats
        p["todo"].append({"e": p["deck"].pop(), "again": False})


def _ready(g: dict, p: dict, h: int) -> list:
    """Her maids who can go now: not in class, stamina > 0 (battle.py:133); most stamina first (as npc.py picks)."""
    out = [(m, _now(g, m, h)) for m in p["maids"] if not (m["class_until"] and m["class_until"] > h)]
    return sorted([x for x in out if x[1]["stamina"]["value"] > 0], key=lambda x: -x[1]["stamina"]["value"])


def _foe_maid(rnd, p: dict, crowd: list, g: dict, h: int):
    """battle._foe: another player's maid not in class (stamina not checked, as the game); up to 5 players tried."""
    for o in rnd.sample([o for o in crowd if o is not p], min(5, len(crowd) - 1)):
        team = [m for m in o["maids"] if not (m["class_until"] and m["class_until"] > h)]
        if team:
            m = rnd.choice(team)
            return m, _now(g, m, h)
    return None, None


def _fights(rnd, h: int, p: dict, crowd: list, g: dict, npc: bool = False) -> None:
    """Sorties while she has one, a fit maid, the fee and no fight running; gem_skip: gems end a fight at once."""
    br, rw, now = g["battle_rules"], g["battle_rewards"], h * 60
    mins, spm = float(br["minutes"]), float(br.get("skip_gems_per_min") or 0)
    while p["sortie"] >= 1 and p["battle_end"] <= now and (ready := _ready(g, p, h)):
        m, me = ready[0]
        attack = not npc and not p["todo"]                           # owner 12-03: the day's events first; left-over tokens -> ⚔ Attack
        t = None if attack or npc else p["todo"][0]                  # an NPC: a random event (npc._sortie)
        e = t["e"] if t else rnd.choice(g["events"])                 # Attack: a random event's fee (sortie.py:33-43)
        F = int(e["mission_fee"])                                    # the event's era.json fee
        fm, fs = _foe_maid(rnd, p, crowd, g, h) if attack or rnd.random() < 0.5 else (None, None)   # battle.py:370 (foe first, 12-03)
        if fs is None and not attack and g["rifts"]:
            fs = {k: {"value": float(v), "max": None} for k, v in rnd.choice(g["rifts"])["stats"].items() if k in STATS}
        if fs is None:
            break                                                    # no foe: 404 before paying (battle.start, owner 12-03)
        ar = (g.get("attack_rules") or {}) if attack and ((g["activity_rules"] or {}).get("attack") or {}).get("fee") else None   # owner 12-05: ⚔ Attack formula
        f = fees.fee(g["activity_rules"], "attack" if attack else "event", {k: me[k]["value"] for k in STATS},
                     {k: fs[k]["value"] for k in STATS}, F, X=(ar or {}).get("x"), Lv=m["lv"], fLv=fm["lv"] if fm else 1)   # the same fee() the game charges
        fee = F if f is None else f                                  # no formula: F, as the game
        if p["coin"] < fee:
            break                                                    # kept for later (the event stays on today's list)
        if t:
            p["todo"].pop(0)
        p["sortie"] -= 1; p["coin"] -= fee; p["tot"]["fee"] += fee   # paid after the foe is found (battle.py start)
        _c(p, "attack" if attack else "event")                       # attack = ⚔ Attack on a player (battle.kind pvp)
        prefer = e.get("prefer") if ar or not attack else None       # owner 12-05: an Attack fights in its random event's stat
        if ar is not None:                                           # owner 12-05: an Attack by levels / points (battle.attack_fight)
            r = battle.attack_fight(ar, {k: {"value": me[k]["value"], "level": m["lv"]} for k in STATS},
                                    {k: {"value": fs[k]["value"], "level": fm["lv"] if fm else 1} for k in STATS}, prefer, br["rounds"])
        else:
            r = battle.simulate(br, {k: me[k]["value"] for k in STATS}, {k: fs[k]["value"] for k in STATS}, prefer, rnd.randrange(1, 2**62))
        end = r["timeline"][-1]                                      # [round, my stamina, foe stamina]
        _c(p, ("attack_win" if r["won"] else None) if attack else ("event_win" if r["won"] else "event_lose"))
        m["s"], m["at"] = battle.after(br, me, fs, r["won"], r["rounds"], prefer, end[1]), h
        m["fights"] = m.get("fights", 0) + 1                         # owner 12-05: N of tomorrow's bonus
        if fm:
            fm["s"], fm["at"] = battle.after(br, fs, me, not r["won"], r["rounds"], prefer, end[2]), h   # the defender too
        if t:
            p["ev_fights"] += 1
            if not r["won"]:                                         # lost: once more today, then tomorrow (owner: 6 + 3 = 9)
                p["ev_lost"] += 1
                if t["again"]:
                    p["carry"].append(t["e"])                        # lost twice: the event itself, for tomorrow
                else:
                    p["todo"].append({"e": t["e"], "again": True})   # lost once: again today
        got, bundles = battle._rewards(rw, r["won"], fee, rnd, fees.attack_payout(ar, rnd) if ar else None)   # Attack: fee x drawn payout
        opened = bundles[: int(rw["bundles"]["pick"])]               # she opens `pick` of them
        x = {"end": now + mins, "coin": got["coin"] + sum(b["amount"] for b in opened if b["kind"] == "coin"),
             "gem": got["gem"] + sum(b["amount"] for b in opened if b["kind"] == "gem")}
        p["fights"] += 1; p["fight_min"] += mins; p["battle_end"] = now + mins
        cost = math.ceil(mins) * spm                                 # battle.skip: minutes left x skip_gems_per_min
        if p["skip"] and spm and p["gem"] >= cost:
            p["gem"] -= cost; p["tot"]["gem_out"] += cost; p["battle_end"] = now; _c(p, "skip")   # ended now: claimed at once
            p["coin"] += x["coin"]; p["gem"] += x["gem"]; p["tot"]["battle"] += x["coin"]; p["tot"]["gem_in"] += x["gem"]
        else:
            p["pending"].append(x)                                   # claimed at a later visit
        if npc:
            p["last_win"] = (e, r["won"])                            # 3b: a won event may bring an offer
            break                                                    # an NPC: one sortie a tick


def _raid(rnd, h: int, p: dict, crowd: list, g: dict) -> None:
    """Settle her raids that ended (raid.settle), then one new raid (raid.start): a crowd victim with min_coins, not robbed
    in cooldown_hours; the coins move at the end by raid_rules.formula on the victim's wallet then."""
    rr, br, now = g["raid_rules"], g["battle_rules"], h * 60
    for x in [x for x in p.setdefault("raids", []) if x["end"] <= now]:
        p["raids"].remove(x); o = x["victim"]
        n = raid.take(rr, x["stats"], int(o["coin"]))                # 0 while raid_rules.formula is unset
        o["coin"] -= n; o["tot"]["robbed"] += n; p["coin"] += n; p["tot"]["raid"] += n
        if n > 0:
            _c(p, "raid_hit")
    if p["raid"] < 1 or p["raid_end"] > now or not (ready := _ready(g, p, h)):
        return
    vs = [o for o in crowd if o is not p and o["coin"] >= int(rr["min_coins"])
          and (o["robbed_at"] is None or h - o["robbed_at"] >= float(rr["cooldown_hours"]))]
    if not vs:
        return                                                       # 404 raid.none: nothing paid (raid.py:55-56)
    (m, me), o, mins = ready[0], rnd.choice(vs), float(rr["minutes"])
    F = int(rnd.choice(g["events"])["mission_fee"]) if g["events"] else 0   # a random event's fee (raid.start)
    fee = fees.fee(g["activity_rules"], "raid", {k: me[k]["value"] for k in STATS}, {}, F) or 0   # no formula: free, as the game
    if p["coin"] < fee:
        return                                                       # 409 points.insufficient: nothing happens
    p["coin"] -= fee; p["tot"]["fee"] += fee
    p["raid"] -= 1; o["robbed_at"] = h; _c(p, "raid")
    m["s"], m["at"] = battle.after(br, me, {}, True, 1, None, me["stamina"]["value"]), h   # raid.py:66
    m["fights"] = m.get("fights", 0) + 1                             # owner 12-05: N of tomorrow's bonus
    end = now + mins
    cost = math.ceil(mins) * float(br.get("skip_gems_per_min") or 0)
    if p["skip"] and cost and p["gem"] >= cost:                      # battle.skip works for raids too (doc 2)
        p["gem"] -= cost; p["tot"]["gem_out"] += cost; end = now; _c(p, "skip")
    p["raid_end"] = end
    p["raids"].append({"end": end, "victim": o, "stats": me})        # settled at her next visit (first read)


def _classes(rnd, h: int, p: dict, g: dict) -> None:
    """Classes that ended add their points (maid_life._finish, owner 12-05: no level up); the scenario's trains / hires
    on their day (first visit)."""
    tr = g["training_rules"] or {}
    for m in p["maids"]:
        if m["class_until"] is not None and m["class_until"] <= h:
            if m.get("class_stat") and "gain" in tr:
                m["s"][m["class_stat"]] += maid_life.class_points(tr, m["lv"], lambda a, b: rnd.randint(a, b))
            m["class_until"], m["class_stat"] = None, None; _c(p, "class_done")
    v = int(p["sc"].get("visits") or 0)
    day, first = (h - p.get("join", 0)) // 24 + 1, bool(v) and h % 24 == min(24 * i // v for i in range(v))   # her day, first visit
    for t_ in [t for t in p["sc"].get("trains") or [] if t["day"] == day and first and "gain" in tr]:
        for m in [m for m in p["maids"] if m["lv"] == int(t_["from"]) and m["class_until"] is None][: int(t_.get("count") or 1)]:
            _start_class(rnd, h, p, g, m, bool(p["skip"]))
    for x in [x for x in p["sc"].get("hires") or [] if x["day"] == day and first]:
        pool = [m for m in g["hires"] if int(m.get("level") or 1) == int(x["level"])]   # era.json reg-maids of that level
        if pool:
            p["maids"].append(_maid(rnd.choice(pool))); _c(p, "hire")


def _wages(crowd: list, wages: dict, unpaid_days: int, g: dict | None = None) -> None:
    """The daily job (maid_life.daily, owner 12-05): each maid's wage (typed on the page, else maid_wage) then her bonus
    (maid_bonus, N = her fights since the last pay day); what the wallet cannot pay is her debt and an unpaid day; unpaid
    unpaid_days days in a row and she leaves. SIM: the debts are paid back from the wallet here, before the day's pay
    (the game pays them from each coin earned)."""
    g = g or {}
    fw, fb = (g.get("maid_wage") or {}).get("formula"), (g.get("maid_bonus") or {}).get("formula")
    calc = lambda f, v: int(max(0, round(formula.evaluate(f, v)))) if f else 0   # noqa: E731
    for p in crowd:
        for m in list(p["maids"]):
            back = min(p["coin"], m.get("debt", 0))                  # debts first
            p["coin"] -= back; m["debt"] = m.get("debt", 0) - back; p["tot"]["wage"] += back
            if back and not m["debt"]:
                m["unpaid"] = 0                                      # all paid off
            w = int(wages.get(str(m["lv"])) or 0) if wages else calc(fw, {"Lv": float(m["lv"])})
            b = calc(fb, {"Lv": float(m["lv"]), "N": float(m.get("fights", 0))}); m["fights"] = 0
            paid = min(p["coin"], w + b); p["coin"] -= paid; p["tot"]["wage"] += paid
            if paid:
                _c(p, "wage")
            if paid < w + b:
                m["debt"] = m.get("debt", 0) + w + b - paid; m["unpaid"] += 1
                if unpaid_days and m["unpaid"] >= unpaid_days:
                    p["maids"].remove(m); p["left"] += 1; _c(p, "maid_left")
            elif not m.get("debt"):
                m["unpaid"] = 0


SUMS = {"coin_slot": "slot", "coin_battle": "battle", "coin_raid": "raid", "gem_out": "gem_out", "coin_fee": "fee",
        "coin_training": "training", "coin_wage": "wage"}           # 玩家等級 amount codes read from the totals


def _c(p: dict, code: str | None, n: float = 1) -> None:
    """owner 12-04: one 玩家等級 code happened n times (or n units); same codes as controller/player_level."""
    if code:
        p["cnt"][code] = p["cnt"].get(code, 0) + n


def _counts(p: dict) -> dict:
    """Every 玩家等級 code for this player so far: the counts, plus the amounts from her totals (head start included)."""
    t = {k: p["tot"][k] + p["tot0"].get(k, 0) for k in TOT}
    return {**p["cnt"], **{code: t[k] for code, k in SUMS.items()}, "gem_in": t["gem_in"] + p["bought"]}   # bought gems are gems in, as the ledger


def _lv(p: dict, g: dict):
    """Her 玩家等級 now (None while player_level_rules has no need / max)."""
    r = g["player_level_rules"]
    return player_level.level(r, player_level.xp(r, _counts(p))) if r else None


def _buy(p: dict, g: dict) -> None:
    """owner 12-04: her scenario's 寶石包 (gem_packs: [{item, per_day, currency}]) from the 商城 list; gives into her wallet."""
    for b in p["sc"].get("gem_packs") or []:
        it, cur = g["shop"].get(b.get("item")), b.get("currency")
        price = ((it or {}).get("prices") or {}).get(cur)
        for _ in range(int(b.get("per_day") or 0) if price else 0):  # not on sale / no price in that currency: nothing
            for x in it["gives"]:
                k, n = x["kind"], int(x["amount"])
                if k in ("coin", "gem", "sortie", "raid"):
                    p[k] += n
                elif k == "spin":
                    p["spins"] += n
                if k == "gem":
                    p["bought"] += n
            _c(p, "buy_gems"); _c(p, f"pay:{cur}", int(price))       # amount in minor units, as pay_order.amount


def _levels(ps: list, days: int) -> list | None:
    """Mean / p10 / p90 of the players' 玩家等級 at the end of each day; None when no level rule is set."""
    if not ps or all(x is None for p in ps for x in p["lvl"]):
        return None
    out = []
    for i in range(days):
        v = sorted(p["lvl"][i] or 0 for p in ps)
        out.append({"mean": sum(v) / len(v), "p10": v[int(0.1 * len(v))], "p90": v[min(len(v) - 1, int(0.9 * len(v)))]})
    return out


def _xp_by_code(ps: list, g: dict) -> dict:
    """xp each code gave, per player over the whole run (codes with points only)."""
    pts = ((g["player_level_rules"] or {}).get("xp")) or {}
    tot: dict = {}
    for p in ps:
        for k, n in _counts(p).items():
            if pts.get(k):
                tot[k] = tot.get(k, 0) + float(pts[k]) * float(n)
    return {k: v / len(ps) for k, v in tot.items()} if ps else {}


def _summary(sc: dict, ps: list, days: int, g: dict) -> dict:
    """Per scenario: players, wallet by day (mean / p10 / p90), totals a day per player, and the gem's worth in coins."""
    n, spm = len(ps), float((g["battle_rules"] or {}).get("skip_gems_per_min") or 0)
    fmin = sum(p["fight_min"] for p in ps)                           # minutes of fighting, all her players
    net = sum(p["tot"]["battle"] - p["tot"]["fee"] for p in ps)      # what fights brought, fees paid
    c = net / fmin if fmin else None                                 # C: coins a minute of fighting
    line = []
    for i in range(days):                                            # wallet at the end of each day
        v = sorted(p["line"][i][0] for p in ps)
        q = lambda f: v[min(len(v) - 1, int(f * len(v)))]            # noqa: E731
        line.append({"mean": sum(v) / n, "p10": q(0.1), "p90": q(0.9), "maids": sum(p["line"][i][1] for p in ps) / n})
    return {"scenario": sc["id"], "name": sc["name"], "players": n, "days": line,
            "totals": {k: sum(p["tot"][k] for p in ps) / n / days for k in TOT},   # a day, one player
            "fights_a_day": sum(p["fights"] for p in ps) / n / days,
            "event_loss": (sum(p["ev_lost"] for p in ps) / ev) if (ev := sum(p["ev_fights"] for p in ps)) else None,   # what simulate() gave "lost_fee": sum(p["lost_fee"] for p in ps) / n,
            "left": sum(p["left"] for p in ps) / n,
            "levels": _levels(ps, days), "xp_by_code": _xp_by_code(ps, g),   # 玩家等級 (owner 12-04)
            "coin_per_min": c, "gem_in_coins": c / spm if c is not None and spm else None}   # 1 gem ≈ C / skip_gems_per_min


def save(db, name: str, params: dict, results: dict) -> dict:
    """Store one run as it was (owner 12-01): the scenarios copied in, so later edits never change an old run."""
    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise AppError(400, "econ.bad_name", "名稱要 1–100 字")
    p = {**params, "scenarios": setting.get(db, "econ_scenarios"),  # the scenarios that produced these results
         "fee_overrides": (setting.get(db, "econ_fee_overrides", None) or {}).get(params.get("era") or "honnoji_1582") or {}}   # and the SIM fees (12-03)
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
