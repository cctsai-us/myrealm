"""對戰 (owner 12-01): the fight is decided on Go! by simulate() from both sides' four stats and the event's preferred
stat (era.json event "prefer"); the battle screen plays the stamina timeline and the clock, then shows the result on the
same screen. One fight at a time per player. Every DB read / write goes through BattleRepo, pbl and the other
controllers; this module never imports sqlalchemy or touches db.* (MVC, owner 11-27). Rules: setting battle_rules;
rewards: setting battle_rewards (both edited on the admin 對戰 page)."""
import math                                                          # skip price per started minute
import random                                                        # seeded fights, the demo foe
import uuid                                                          # ids

from controller import asset, era as era_c, letter, pbl, setting, sortie   # pictures, era.json, the event's rift, ledger, settings, maids
from helper.errors import AppError                                   # 4xx answers
from helper.time import now_ms                                       # clocks
from model.battle import Battle, BattleRepo                          # the table and its Repo

STATS = ("strength", "intelligence", "endurance", "stamina")         # both panels show all four; only stamina falls
POSE = {"me": "fight_b_90", "foe": "fight_b_-30"}                  # my maid faces right (left side), the foe faces left


# ---------- the rule: pure computation, no DB (the admin simulator uses it too) ----------

def simulate(rules: dict, a: dict, b: dict, prefer: str | None, seed: int) -> dict:
    """One fight. a / b: {strength, intelligence, endurance, stamina} (numbers). Each round both attack, in a random
    order (fair): hit chance = hit_base + hit_int * (I_att - I_def) / (I_att + I_def); damage = base_dmg * S_att /
    (S_att + E_def) * a spread of +-spread; a critical (chance crit * I_att / I_def) multiplies it by crit_x. The
    event's preferred stat (owner 12-01): the side with more of it hits harder, damage x (1 + prefer_bonus *
    (P_att - P_def) / (P_att + P_def)). The fight stops the moment someone reaches 0 stamina; after `rounds` rounds the
    higher share of stamina left wins. Returns {won (a won), rounds, timeline [[round, a stamina, b stamina]]}."""
    rnd = random.Random(seed)                                        # the same seed always gives the same fight
    A, B = ({k: max(1.0, float(s[k])) for k in STATS} for s in (a, b))   # never 0 (no division by 0)
    ha, hb = float(a["stamina"]), float(b["stamina"])               # stamina left
    line = [[0, round(ha, 1), round(hb, 1)]]                         # the start
    r = 0

    def hit(att: dict, dfn: dict) -> float:                          # one attack's damage (0 = missed)
        if rnd.random() >= rules["hit_base"] + rules["hit_int"] * (att["intelligence"] - dfn["intelligence"]) / (att["intelligence"] + dfn["intelligence"]):
            return 0.0
        dmg = rules["base_dmg"] * att["strength"] / (att["strength"] + dfn["endurance"]) * rnd.uniform(1 - rules["spread"], 1 + rules["spread"])
        if prefer in STATS:                                          # the scene's stat: the side with more of it hits harder
            dmg *= 1 + rules["prefer_bonus"] * (att[prefer] - dfn[prefer]) / (att[prefer] + dfn[prefer])
        if rnd.random() < rules["crit"] * att["intelligence"] / dfn["intelligence"]:
            dmg *= rules["crit_x"]                                   # a critical
        return dmg

    for r in range(1, int(rules["rounds"]) + 1):
        for a_first in ((True, False) if rnd.random() < 0.5 else (False, True)):   # who strikes first: a coin toss each round
            if a_first:
                hb = max(0.0, hb - hit(A, B))
            else:
                ha = max(0.0, ha - hit(B, A))
            if ha <= 0 or hb <= 0:
                break                                                # down: the other side cannot strike back this round
        line.append([r, round(ha, 1), round(hb, 1)])
        if ha <= 0 or hb <= 0:
            break                                                    # someone fell: the fight ends early
    won = hb <= 0 if (ha <= 0 or hb <= 0) else ha / max(1.0, a["stamina"]) >= hb / max(1.0, b["stamina"])
    return {"won": bool(won), "rounds": r, "timeline": line}


def _rewards(rw: dict, won: bool, fee: int, rnd: random.Random) -> tuple[dict, list]:
    """Setting battle_rewards: {coin, gem, egg} and, on a win, the shuffled bundles [{tier, kind, amount}]."""
    pick = lambda v: rnd.randint(v[0], v[1]) if isinstance(v, list) else v   # [min, max] or a number
    side = rw["win" if won else "lose"]
    rewards = {"coin": int(fee * side.get("coin_x", 0)), "gem": int(pick(side.get("gem", 0))), "egg": int(pick(side.get("egg", 0)))}
    bundles = []
    if won:
        for tier in rnd.sample(rw["bundles"]["tiers"], len(rw["bundles"]["tiers"])):   # big / mid / mid / small, shuffled
            items = rw["bundles"]["items"][tier]
            it = rnd.choices(items, weights=[i.get("weight", 1) for i in items])[0]
            amt = int(fee * it["amount"]) if it["kind"] == "coin_x" else int(pick(it["amount"]))
            bundles.append({"tier": tier, "kind": "coin" if it["kind"] == "coin_x" else it["kind"], "amount": amt})
    return rewards, bundles


# ---------- the player ----------

def start(db, p, maid_id: str, era: str | None, event: str | None) -> dict:
    """Go!: pay the fee and one attack, decide the fight, store it. 409 battle.running while one is on the clock."""
    if p is None:
        raise AppError(401, "player.none", "請先登入")
    now = now_ms()
    repo = BattleRepo(db)
    if repo.running(p.id, now):
        raise AppError(409, "battle.running", "目前的戰鬥還沒結束")
    s = sortie.maids(db, p, era, event)                              # the same list 出擊準備 showed (maids, fee, foe place)
    me = next((m for m in s["maids"] if m["id"] == maid_id), None)
    if me is None:
        raise AppError(404, "battle.maid", "沒有這位女僕")
    d = era_c.get_data(db, era) if era else None                     # the event's era.json
    ev = next((e for st in (d or {}).get("sites") or [] for e in st.get("events") or [] if e.get("id") == event), None)
    rules, rw = setting.get(db, "battle_rules"), setting.get(db, "battle_rewards")
    fee = int(s["cost"] or 0)
    bid = uuid.uuid4().hex                                           # this request's ledger keys
    pbl.award_many(db, p.id, [("sortie", -1, "battle_start", f"battle:{bid}:sortie")] +   # one attack (三把刀), then the fee
                   ([("coin", -fee, "battle_fee", f"battle:{bid}:fee")] if fee else []))  # 409 points.insufficient when short
    foe = _foe(db, p, s["maids"], maid_id, era, d, event)            # DEMO foe until attacks on players exist
    seed = random.randrange(1, 2**62)
    mine = {"name": me["name"], "image": me["image"], "pose": _pose(db, maid_id, "me"), "stats": {k: me["stats"][k] for k in STATS}}
    f = simulate(rules, {k: mine["stats"][k]["value"] or 0 for k in STATS}, {k: foe["stats"][k]["value"] or 0 for k in STATS},
                 (ev or {}).get("prefer"), seed)
    rewards, bundles = _rewards(rw, f["won"], fee, random.Random(seed + 1))
    full = int(rules["minutes"] * 60_000)                            # the whole clock
    b = repo.add(Battle(player_id=p.id, maid_id=uuid.UUID(maid_id), era_code=era, event_id=event, prefer=(ev or {}).get("prefer"),
                        fee=fee, me=mine, foe=foe, seed=seed, won=f["won"], rounds=f["rounds"], timeline=f["timeline"],
                        rewards=rewards, bundles=bundles, started_at=now, full_ms=full,
                        ends_at=now + full * f["rounds"] // int(rules["rounds"])))   # someone fell early: the clock stops there
    return view(db, b)


def current(db, p) -> dict | None:
    """The fight to show: the running one, or the newest ended one not yet looked at. Ended: rewards credited once."""
    b = BattleRepo(db).latest(p.id) if p else None
    if b is None or (b.credited_at and len(b.opened) >= _pick(db, b)):
        return None                                                  # nothing to show
    if b.ends_at <= now_ms() and not b.credited_at:
        _credit(db, p, b)
    return view(db, b)


def skip(db, p, battle_id: uuid.UUID) -> dict:
    """Pay gems to finish now (rules.skip_gems_per_min per started minute left)."""
    b = _mine(db, p, battle_id)
    left = b.ends_at - now_ms()
    if left <= 0:
        raise AppError(409, "battle.over", "戰鬥已經結束")
    price = math.ceil(left / 60_000) * int(setting.get(db, "battle_rules")["skip_gems_per_min"])
    pbl.award_many(db, p.id, [("gem", -price, "battle_skip", f"battle:{b.id}:skip")])   # 409 when gems are short
    b.ends_at, b.skipped = now_ms(), True
    BattleRepo(db).save(b)
    _credit(db, p, b)
    return view(db, b)


def open_bundle(db, p, battle_id: uuid.UUID, i: int) -> dict:
    """Open bundle i (up to `pick`); its contents go to the ledger at once."""
    b = _mine(db, p, battle_id)
    if not b.credited_at or not 0 <= i < len(b.bundles) or i in b.opened or len(b.opened) >= _pick(db, b):
        raise AppError(409, "battle.bundle", "這個包袱不能開")
    it = b.bundles[i]
    if it["kind"] in ("coin", "gem"):                                # eggs: with the inventory proposal
        pbl.award_many(db, p.id, [(it["kind"], it["amount"], "battle_bundle", f"battle:{b.id}:b{i}")])
    b.opened = [*b.opened, i]
    BattleRepo(db).save(b)
    return view(db, b)


def view(db, b: Battle) -> dict:
    """What the battle screen needs."""
    pick = _pick(db, b)
    return {"id": str(b.id), "me": b.me, "foe": b.foe, "prefer": b.prefer, "place": _place(db, b),
            "starts_at": b.started_at, "full_ms": b.full_ms, "ends_at": b.ends_at, "rounds_max": int(setting.get(db, "battle_rules")["rounds"]),
            "timeline": b.timeline, "skip_gems_per_min": int(setting.get(db, "battle_rules")["skip_gems_per_min"]),
            "result": {"won": b.won, "rewards": b.rewards, "bundles": b.bundles, "opened": b.opened, "pick": pick} if b.ends_at <= now_ms() else None,
            "background": _background(db, b)}


# ---------- the admin 對戰 page ----------

def admin_simulate(db, a: dict, b: dict, prefer: str | None, n: int) -> dict:
    """n fights with the current rules: win rate, mean rounds, mean stamina left, and one sample timeline."""
    rules = setting.get(db, "battle_rules")
    runs = [simulate(rules, a, b, prefer, s) for s in range(1, n + 1)]
    return {"n": n, "win_rate": sum(r["won"] for r in runs) / n, "rounds": sum(r["rounds"] for r in runs) / n,
            "left_a": sum(r["timeline"][-1][1] for r in runs) / n, "left_b": sum(r["timeline"][-1][2] for r in runs) / n,
            "sample": runs[0]["timeline"]}


def admin_list(db, limit: int, player_id: uuid.UUID | None) -> list[dict]:
    """Newest fights first."""
    return [{"id": str(b.id), "player_id": str(b.player_id), "me": b.me.get("name"), "foe": {k: b.foe.get(k) for k in ("kind", "name")},
             "era": b.era_code, "event": b.event_id, "prefer": b.prefer, "fee": b.fee, "won": b.won, "rounds": b.rounds,
             "started_at": b.started_at, "ends_at": b.ends_at, "skipped": b.skipped, "credited_at": b.credited_at,
             "rewards": b.rewards, "opened": b.opened, "timeline": b.timeline} for b in BattleRepo(db).recent(limit, player_id)]


# ---------- helpers ----------

def _mine(db, p, battle_id: uuid.UUID) -> Battle:
    b = BattleRepo(db).get(battle_id)
    if b is None or p is None or b.player_id != p.id:
        raise AppError(404, "battle.none", "沒有這場戰鬥")
    return b


def _pick(db, b: Battle) -> int:
    return int(setting.get(db, "battle_rewards")["bundles"]["pick"]) if b.won else 0


def _credit(db, p, b: Battle) -> None:
    """The fight's own rewards (coin, gem) into the ledger, once (idempotent keys). Eggs: the inventory proposal."""
    items = [(k, int(b.rewards.get(k) or 0), "battle_reward", f"battle:{b.id}:{k}") for k in ("coin", "gem") if b.rewards.get(k)]
    if items:
        pbl.award_many(db, p.id, items)
    b.credited_at = now_ms()
    BattleRepo(db).save(b)


def _pose(db, maid_id: str, side: str) -> str | None:
    pics = sorted((a for a in asset.approved(db, maid_id=maid_id) if a.variant == POSE[side]), key=lambda a: a.created_at, reverse=True)
    return f"/api/v1/assets/{pics[0].id}" if pics else None


def _foe(db, p, maids: list, maid_id: str, era: str | None, d: dict | None, event: str | None) -> dict:
    """DEMO (as today): half the time the event's rift, else another maid; marked demo."""
    if d is not None and random.random() < 0.5:
        rf = letter.rift(db, p, era, d, event)
        if rf is None:
            pool = ((d.get("universe") or {}).get("rift") or {}).get("list") or []
            x = random.choice(pool) if pool else None
            rf = x and {"id": x.get("id"), "name": x.get("name") or {}, "level": x.get("level") or random.randint(1, 5), "image": None}
        if rf is not None:
            return {"kind": "rift", "id": rf["id"], "name": rf["name"], "image": rf["image"], "pose": None, "level": rf["level"],
                    "stats": {k: {"value": random.randint(25, 95), "max": 100, "level": rf["level"]} for k in STATS}, "demo": True}
    o = random.choice([m for m in maids if m["id"] != maid_id] or maids)
    return {"kind": "maid", "id": o["id"], "name": o["name"], "image": o["image"], "pose": _pose(db, o["id"], "foe"),
            "stats": {k: dict(o["stats"][k]) for k in STATS}, "demo": True}


def _place(db, b: Battle) -> dict:
    d = era_c.get_data(db, b.era_code) if b.era_code else None
    for st in (d or {}).get("sites") or []:
        for e in st.get("events") or []:
            if e.get("id") == b.event_id:
                return {"era": d.get("name") or {}, "site": st.get("name") or {}, "event": e.get("title") or {}}
    return {}


def _background(db, b: Battle) -> str | None:
    d = era_c.get_data(db, b.era_code) if b.era_code else None
    ev = next((e for st in (d or {}).get("sites") or [] for e in st.get("events") or [] if e.get("id") == b.event_id), None)
    pg = next((x for x in (ev or {}).get("pages") or [] if x.get("kind") == "rift" and (x.get("scene") or {}).get("asset_id")), None)
    return f"/api/v1/assets/{pg['scene']['asset_id']}" if pg else None
