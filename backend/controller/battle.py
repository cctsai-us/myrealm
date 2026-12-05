"""對戰 (owner 12-01): the fight is decided on Go! by simulate() from both sides' four stats and the event's preferred
stat (era.json event "prefer"); the battle screen plays the stamina timeline and the clock, then shows the result on the
same screen. One fight at a time per player. Every DB read / write goes through BattleRepo, pbl and the other
controllers; this module never imports sqlalchemy or touches db.* (MVC, owner 11-27). Rules: setting battle_rules;
rewards: battle_rewards by era (owner 12-05: era.json rules, else the shared setting; admin 費用 page)."""
import json                                                          # the Attack pop-up's draw in Redis
import math                                                          # skip price per started minute
import random                                                        # seeded fights, the demo foe
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # the fight's id, known before it is stored (its escrow book)

from controller import asset, era as era_c, fees, letter, scene, live, maid_life, maid_log, maid_state, pbl, player, setting, sortie   # era.json, the event's rift, live push, my maids, stats, ledger, owners, settings, fee
from core.redis import get_redis                                     # the Attack pop-up's draw (owner 12-05)
from helper import formula                                           # battle_rules.stat_formula (owner 12-02)
from helper.errors import AppError                                   # 4xx answers
from helper.time import now_ms                                       # clocks
from model.battle import Battle, BattleRepo                          # the table and its Repo
from model.maid import MaidRepo                                      # the offer a won fight brought
from model.player import PlayerRepo                                  # the foe's player

STATS = ("strength", "intelligence", "endurance", "stamina")         # both panels show all four; only stamina falls
POSE = {"me": "battle_fight_r", "foe": "battle_fight_l"}           # 07's slot names (12-01): my maid faces right, the foe faces left


# ---------- the rule: pure computation, no DB (the admin simulator uses it too) ----------

NAMES = {"won", "rounds", "rounds_max", "S", "I", "E", "T", "S_max", "I_max", "E_max", "T_max",
         "fS", "fI", "fE", "fT", "P", "fP", "T_left"}               # the variables a stat formula may use (owner 12-02)
_V = {"strength": "S", "intelligence": "I", "endurance": "E", "stamina": "T"}   # stat -> its letter


def check_rules(value: dict) -> None:
    """400 when battle_rules.stat_formula has a stat that is not one of the four, or a bad formula (setting PUT)."""
    for k, expr in ((value or {}).get("stat_formula") or {}).items():
        if k not in STATS:
            raise AppError(400, "formula.bad", f"沒有這項能力：{k}")
        if expr not in (None, ""):
            formula.check(expr, NAMES)


def after(rules: dict, me: dict, foe: dict, won: bool, rounds: int, prefer: str | None, left: float) -> dict:
    """Her four stats AFTER the game (owner 12-02): battle_rules.stat_formula, one formula per stat, gives the value;
    a stat without a formula keeps its value, except stamina, which then keeps what the fight left her (`left`).
    me / foe: {stat: {"value", "max"}} (a rift has no max: her value). Each result 0..her max."""
    val = lambda side, k: float((side.get(k) or {}).get("value") or 0)   # noqa: E731
    top = lambda side, k: float((side.get(k) or {}).get("max") or val(side, k))   # noqa: E731
    v = {"won": 1.0 if won else 0.0, "rounds": float(rounds), "rounds_max": float(rules["rounds"]), "T_left": float(left),
         "P": val(me, prefer) if prefer in STATS else 0.0, "fP": val(foe, prefer) if prefer in STATS else 0.0}
    for k, c in _V.items():
        v[c], v[c + "_max"], v["f" + c] = val(me, k), top(me, k), val(foe, k)
    fs = rules.get("stat_formula") or {}
    out = {}
    for k, c in _V.items():
        x = formula.evaluate(fs[k], v) if fs.get(k) else (float(left) if k == "stamina" else v[c])
        out[k] = int(round(max(0.0, min(v[c + "_max"], x))))           # 0..her max
    return out


def _curve(seed: int, side: str, steps: int, f: float) -> float:
    """0 -> 1 as the clock goes 0 -> 1, in uneven steps drawn from the fight's seed (not a straight line), so the end
    value cannot be read from the first seconds of the stamina bar. Server only."""
    rnd = random.Random(seed * 2 + (side == "foe"))                  # the same fight: the same curve on every read
    w = [rnd.random() + 0.25 for _ in range(max(1, steps))]          # one uneven piece per round
    tot, pos, at = sum(w), f * len(w), 0.0
    for i, x in enumerate(w):
        if pos <= i + 1:
            return (at + x * (pos - i)) / tot                        # inside piece i
        at += x
    return 1.0

def attack_fight(ar: dict | None, me: dict, foe: dict, prefer: str | None, rounds: int) -> dict:
    """Owner 12-05: an Attack (players only) has no dice. me / foe: {stat: {value, level}}. In the event's stat: the
    higher level wins; same -> the higher stamina level; same -> the higher points ((level - 1) x 100 + value, e.g. 15 at
    Lv.2 = 115); all the same -> mine (as simulate). My stamina left = int(x x my stamina) with x from
    attack_rules.stamina_left by points diff (mine - foe's) >= diff_min; not set: all kept on a win, 0 on a loss. The foe
    ends at 0 when I win, else keeps hers. Same shape as simulate (the timeline is a straight line; the screen curves it)."""
    lv = lambda s, k: int((s.get(k) or {}).get("level") or 1)       # noqa: E731
    val = lambda s, k: float((s.get(k) or {}).get("value") or 0)    # noqa: E731
    pts = lambda s: (lv(s, prefer) - 1) * 100 + val(s, prefer)      # noqa: E731
    steps = ((lv(me, prefer), lv(foe, prefer)), (lv(me, "stamina"), lv(foe, "stamina")), (pts(me), pts(foe)))
    won = next((a > b for a, b in steps if a != b), True)           # the first difference decides
    sl = (ar or {}).get("stamina_left") or {}
    lo, xs, diff = sl.get("diff_min") or [], sl.get("x") or [], pts(me) - pts(foe)
    i = max((j for j, m in enumerate(lo) if diff >= m), default=None)   # the last band the diff reaches
    a0, b0 = val(me, "stamina"), val(foe, "stamina")
    a1 = float(int(xs[i] * a0)) if i is not None and i < len(xs) else (a0 if won else 0.0)
    b1 = 0.0 if won else b0
    n = max(1, int(rounds))
    return {"won": bool(won), "rounds": n, "diff": diff,
            "timeline": [[r, round(a0 + (a1 - a0) * r / n, 1), round(b0 + (b1 - b0) * r / n, 1)] for r in range(n + 1)]}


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


def _rewards(rw: dict, won: bool, fee: int, rnd: random.Random, payout: float | None = None) -> tuple[dict, list]:
    """Setting battle_rewards: {coin, gem, egg} and, on a win, the shuffled bundles [{tier, kind, amount}].
    payout: an Attack win's coins = fee x payout (owner 12-05: attack_rules, drawn before the fight) instead of win.coin_x."""
    pick = lambda v: rnd.randint(v[0], v[1]) if isinstance(v, list) else v   # [min, max] or a number
    side = rw["win" if won else "lose"]
    rewards = {"coin": int(fee * (payout if won and payout is not None else side.get("coin_x", 0))), "gem": int(pick(side.get("gem", 0))), "egg": int(pick(side.get("egg", 0)))}
    bundles = []
    if won:
        for tier in rnd.sample(rw["bundles"]["tiers"], len(rw["bundles"]["tiers"])):   # big / mid / mid / small, shuffled
            items = rw["bundles"]["items"][tier]
            w = [max(0.0, float(i.get("weight", 1) or 0)) for i in items]
            if not items or sum(w) <= 0:                             # owner 12-05: every weight 0 = an empty bag (was a 500)
                bundles.append({"tier": tier, "kind": (items[0]["kind"] if items else "coin").replace("coin_x", "coin"), "amount": 0})
                continue
            it = rnd.choices(items, weights=w)[0]
            amt = int(fee * it["amount"]) if it["kind"] == "coin_x" else int(pick(it["amount"]))
            bundles.append({"tier": tier, "kind": "coin" if it["kind"] == "coin_x" else it["kind"], "amount": amt})
    return rewards, bundles


# ---------- the player ----------

def start(db, p, maid_id: str, era: str | None, event: str | None, preview: str | None = None, rift_id: str | None = None, rift_level: int | None = None) -> dict:
    """Go!: pay the fee and one attack, decide the fight, store it. 409 battle.running while one is on the clock.
    preview (owner 12-05): an Attack fights the foe, fee and payout the pop-up showed (attack_preview)."""
    if p is None:
        raise AppError(401, "player.none", "請先登入")
    now = now_ms()
    release_due(db)                                                  # owner 12-05: no Attack payout stays held
    repo = BattleRepo(db)
    if repo.running(p.id, now, "attack"):                            # owner 12-02: a raid never blocks a sortie
        raise AppError(409, "battle.running", "目前的戰鬥還沒結束")
    sortie.maids(db, p, era, event, rift_id, rift_level)             # as 出擊準備 (owner 12-05: a wrong rift is a 404 here): her start maids of this era (the fee: fees.fee below)
    me = maid_life.usable(db, p, maid_id)                            # mine, here, not in class (owner 12-01)
    if (me["stats"]["stamina"]["value"] or 0) <= 0:
        raise AppError(409, "maid.tired", "這位女僕體力不足")        # she fights with the stamina she has now
    a = None
    if event is None:                                                # ⚔ Attack: the foe drawn on Go! (the pop-up), else drawn now
        a = _preview_take(p, maid_id, preview) if preview else _draw_attack(db, p, me)
    attack = a is not None                                           # owner 12-05: ⚔ Attack (no event given, its formula set)
    if attack:
        era, event, foe, fee, payout, held = a["era"], a["event"], a["foe"], a["fee"], a["payout"], a["held"]
        ev = {"prefer": a["prefer"]}                                 # the random event's stat
        ar = setting.for_era(db, "attack_rules", era, None, None) or {}   # this era's Attack rules (win / loss, stamina left)
    else:
        act = setting.for_era(db, "activity_rules", era, None, None)  # owner 12-05: 費用 rules by era (經費公式)
        d = era_c.get_data(db, era) if era else None                 # the event's era.json
        ev = next((e for st in (d or {}).get("sites") or [] for e in st.get("events") or [] if e.get("id") == event), None)
        foe = _foe(db, p, era, d, event, rift_id, rift_level)        # the event's rift: page 3's (owner 12-05; first: the fee needs it)
        F = int((ev or {}).get("mission_fee") or 0)                  # the event's era.json fee (no more random demo fee)
        me_v = {k: me["stats"][k]["value"] or 0 for k in STATS}      # my maid's stats now
        fee = fees.fee(act, "event", me_v, {k: (foe["stats"].get(k) or {}).get("value") or 0 for k in STATS}, F)   # owner 12-03: by formula
        fee = F if fee is None else fee                              # no formula: the event's fee, as before
        payout, held = None, 0                                       # wins pay battle_rewards.win.coin_x (the bank, as before)
    rules, rw = setting.for_player(db, "battle_rules", p.id), setting.for_era(db, "battle_rewards", era)   # this era's rewards (owner 12-05)
    # owner 12-05: the whole fight and its rewards first; money moves only when nothing can fail any more
    if not foe.get("pose") and foe.get("kind") != "rift":            # owner 12-02: no fight picture -> a stand-in; owner 12-05: never for a rift
        foe["pose"] = asset.fight_fallback(db)
    seed = random.randrange(1, 2**62)
    mine = {"name": me["name"], "image": me["image"], "pose": maid_life.pic_of(db, p.id, maid_id, POSE["me"]), "stats": {k: me["stats"][k] for k in STATS}}
    f = attack_fight(ar, mine["stats"], foe["stats"], (ev or {}).get("prefer"), rules["rounds"]) if attack else \
        simulate(rules, {k: mine["stats"][k]["value"] or 0 for k in STATS}, {k: foe["stats"][k]["value"] or 0 for k in STATS},
                 (ev or {}).get("prefer"), seed)                     # owner 12-05: an Attack by levels / points, an Event by dice
    rewards, bundles = _rewards(rw, f["won"], fee, random.Random(seed + 1), payout)   # Attack: fee x the drawn payout
    if held:
        rewards.update(payer=foe["player_id"], held=held)            # owner 12-05: whose coins sit in escrow, and how many
        if f["won"]:
            rewards["coin"] = held                                   # the win's coins = exactly what was held
    me_after = after(rules, mine["stats"], foe["stats"], f["won"], f["rounds"], (ev or {}).get("prefer"), f["timeline"][-1][1])   # owner 12-02
    foe_after = after(rules, foe["stats"], mine["stats"], not f["won"], f["rounds"], (ev or {}).get("prefer"), f["timeline"][-1][2]) \
        if foe["kind"] == "maid" else None                           # a rift: era.json, never changes
    bid = uuid.uuid4().hex                                           # this request's ledger keys
    pbl.award_many(db, p.id, [("sortie", -1, "battle_start", f"battle:{bid}:sortie")] +   # one attack (三把刀), then the fee
                   ([("coin", -fee, "battle_fee", f"battle:{bid}:fee")] if fee else []))  # 409 points.insufficient when short
    battle_id = uuid7()                                              # owner 12-05: the escrow book is this fight's
    if held:                                                         # owner 12-05 (A): the foe's payout held from Go!, win or lose
        try:
            pbl.transfer(db, ("player", uuid.UUID(foe["player_id"])), ("escrow", str(battle_id)), "coin", held,
                         "attack_escrow", f"battle:{battle_id}:escrow")
        except AppError:                                             # the foe spent it a moment ago: give my attack and fee back
            pbl.award_many(db, p.id, [("sortie", 1, "battle_refund", f"battle:{bid}:sortie_back")] +
                           ([("coin", fee, "battle_refund", f"battle:{bid}:fee_back")] if fee else []))
            raise AppError(404, "battle.no_foe", "現在找不到對手") from None
    full = int(rules["minutes"] * 60_000)                            # the whole clock
    b = repo.add(Battle(id=battle_id, player_id=p.id, maid_id=maid_id, era_code=era, event_id=event, prefer=(ev or {}).get("prefer"),
                        fee=fee, me=mine, foe=foe, seed=seed, won=f["won"], rounds=f["rounds"], timeline=f["timeline"],
                        rewards=rewards, bundles=bundles, started_at=now, full_ms=full, me_after=me_after, foe_after=foe_after,
                        ends_at=now + full))                         # owner 12-02: always the whole clock (an early stop would tell the result)
    maid_log.record_now(db, p.id, maid_id, "sortie", data={"attack": attack, "era": era, "event": event, "fee": fee,
                        "foe": {"kind": foe.get("kind"), "name": (foe.get("name") or {}).get("zh_tw"), "owner": foe.get("owner")}}, ref=b.id)   # owner 12-05: 女僕履歷
    return view(db, b)


# ---------- ⚔ Attack: the foe, fee and payout drawn on Go!, shown in the pop-up, fought on Attack! (owner 12-05) ----------

K_PREVIEW = "attack_preview:"                                        # Redis key per pop-up; the fight takes it once
PREVIEW_S = 600                                                      # the pop-up's draw is kept 10 minutes


def _draw_attack(db, p, me: dict) -> dict | None:
    """A random published event (its era, its stat), then a player's maid whose owner can pay what I may win (ledger B):
    fee by this era's Attack formula, payout drawn by its odds. None = no event or no Attack formula (the old sortie)."""
    pick = random.choice(letter.published(db) or [None])
    if pick is None:
        return None
    era, _d, _s, ev = pick
    act = setting.for_era(db, "activity_rules", era, None, None)     # this era's 經費公式
    if not ((act or {}).get("attack") or {}).get("fee"):
        return None
    pf, ar = ev.get("prefer"), setting.for_era(db, "attack_rules", era, None, None) or {}   # this era's Attack X + payout odds
    win_x = float((setting.for_era(db, "battle_rewards", era)["win"]).get("coin_x") or 0)   # no payout odds: the win coins x the fee
    for _ in range(5):                                               # only a foe whose wallet can pay what I may win
        foe = _foe(db, p, era, None, ev.get("id"))                   # no era.json: never the rift (Attack = players only, owner 12-03)
        fee = fees.fee(act, "attack", {k: me["stats"][k]["value"] or 0 for k in STATS},
                       {k: (foe["stats"].get(k) or {}).get("value") or 0 for k in STATS}, int(ev.get("mission_fee") or 0),
                       X=ar.get("x"), Lv=(me["stats"].get(pf) or {}).get("level"), fLv=(foe["stats"].get(pf) or {}).get("level"))   # e.g. X * max(Lv, fLv)
        fee = int(ev.get("mission_fee") or 0) if fee is None else fee   # X not set yet: the event's fee, as before
        payout = fees.attack_payout(ar, random.Random())             # the win's multiplier (x the fee); None = not set
        held = int(fee * (payout if payout is not None else win_x))  # what the foe pays if I win
        if foe.get("player_id") and pbl.balance(db, uuid.UUID(foe["player_id"]), "coin") >= held:
            return {"era": era, "event": ev.get("id"), "prefer": pf, "foe": foe, "fee": fee, "payout": payout, "held": held}
    raise AppError(404, "battle.no_foe", "現在找不到對手")             # nobody drawn could pay


def attack_preview(db, p, maid_id: str) -> dict:
    """Go! on the Attack screen (owner 12-05): draw the foe and the amounts, keep them for Attack!, show them in the
    pop-up: the foe's avatar + nickname, the payout (what I win), the fee, my coins (short = Attack! greyed)."""
    if p is None:
        raise AppError(401, "player.none", "請先登入")
    release_due(db)
    if BattleRepo(db).running(p.id, now_ms(), "attack"):
        raise AppError(409, "battle.running", "目前的戰鬥還沒結束")
    me = maid_life.usable(db, p, maid_id)                            # mine, here, not in class
    if (me["stats"]["stamina"]["value"] or 0) <= 0:
        raise AppError(409, "maid.tired", "這位女僕體力不足")
    a = _draw_attack(db, p, me)
    if a is None:
        raise AppError(409, "attack.off", "Attack 還沒開放")          # no published event / no Attack formula
    tok = uuid.uuid4().hex                                           # this pop-up's draw
    get_redis().setex(K_PREVIEW + tok, PREVIEW_S, json.dumps({**a, "player": str(p.id), "maid": maid_id}, ensure_ascii=False))
    coin = pbl.balance(db, p.id, "coin")
    return {"preview": tok, "foe": {"nickname": a["foe"].get("owner"), "picture": a["foe"].get("owner_picture")},
            "payout": a["held"], "fee": a["fee"], "coin": coin, "short": coin < a["fee"]}


def _preview_take(p, maid_id: str, tok: str) -> dict:
    """The pop-up's draw, once (read and delete); 409 when it timed out or is not this player's / maid's."""
    r = get_redis()
    raw = r.get(K_PREVIEW + tok) if tok.isalnum() else None
    if raw and not r.delete(K_PREVIEW + tok):                        # taken by another request a moment ago: once only
        raw = None
    a = json.loads(raw) if raw else None
    if not a or a.get("player") != str(p.id) or a.get("maid") != maid_id:
        raise AppError(409, "attack.preview_gone", "對手已經換了，請再按一次 Go!")
    return a


def current(db, p, kind: str = "attack") -> dict | None:
    """The fight to show: the running one, or the newest ended one not yet looked at. Ended: rewards credited once.
    kind (owner 12-02): sorties and raids apart; a raid has no screen, the game only reads its clock and settles it."""
    release_due(db)                                                  # owner 12-05: no Attack payout stays held
    b = BattleRepo(db).latest(p.id, kind) if p else None
    if b is None:
        return None
    if b.credited_at and _done(db, b):
        return None                                                  # seen already and nothing left to do on it
    if b.ends_at <= now_ms() and not b.credited_at:
        _credit(db, p, b)                                            # the first read after the end: settle, show the result once
    return view(db, b)


def _gone(b: Battle) -> bool:
    """The 領取 deadline passed (owner 12-02: then the coins, gems and bundles are gone)."""
    return b.claim_until is not None and b.claim_until <= now_ms()


def _done(db, b: Battle) -> bool:
    """Nothing left on this fight's result: a raid once settled; a sortie once its rewards are collected and its bundle
    picks used, or once its deadline passed."""
    if b.kind == "raid" or _gone(b):
        return True
    paid = b.claimed_at is not None or not any(int(b.rewards.get(k) or 0) for k in ("coin", "gem"))
    return paid and (not b.bundles or len(b.opened) >= _pick(db, b))


def claim(db, p, battle_id: uuid.UUID) -> dict:
    """領取 (owner 12-02): the fight's coins and gems into the wallet, before the deadline, once."""
    b = _mine(db, p, battle_id)
    if b.kind != "attack" or not b.credited_at:
        raise AppError(409, "battle.not_over", "戰鬥還沒結束")
    if b.claimed_at:
        raise AppError(409, "battle.claimed", "已經領取過了")
    if _gone(b):
        _release(db, b)                                              # owner 12-05: held coins go back to the foe
        raise AppError(410, "battle.claim_gone", "戰利品已經消失")
    paid = _release(db, b)                                           # owner 12-05: a won Attack: the foe's held coins -> me
    items = [(k, int(b.rewards.get(k) or 0), "battle_reward", f"battle:{b.id}:{k}") for k in ("coin", "gem")
             if b.rewards.get(k) and not (k == "coin" and paid)]     # those coins came from the foe, not the bank
    if items:
        pbl.award_many(db, p.id, items)                              # the keys the old auto-credit used: a retry writes nothing new
    b.claimed_at = now_ms()
    BattleRepo(db).save(b)
    return {"battle": view(db, b), "coin": _coin(db, p)}             # the new coin count: the flying coins land on it


def unclaimed(db, p) -> dict:
    """我的戰場 (owner 12-02): won sorties whose rewards or bundles still wait, with their deadline."""
    out = []
    for b in BattleRepo(db).unclaimed(p.id, now_ms()):
        if not _done(db, b):
            out.append({"id": str(b.id), "place": _place(db, b), "rewards": b.rewards, "claimed": b.claimed_at is not None,
                        "bundles": b.bundles, "opened": b.opened, "pick": _pick(db, b), "claim_until": b.claim_until})
    return {"battles": out}


def _coin(db, p) -> int:
    return next((x["balance"] for x in pbl.balances(db, p.id)["balances"] if x["kind"] == "coin"), 0)


def skip(db, p, battle_id: uuid.UUID) -> dict:
    """Pay gems to finish now (rules.skip_gems_per_min per started minute left)."""
    b = _mine(db, p, battle_id)
    left = b.ends_at - now_ms()
    if left <= 0:
        raise AppError(409, "battle.over", "戰鬥已經結束")
    price = math.ceil(left / 60_000) * int(setting.for_player(db, "battle_rules", p.id)["skip_gems_per_min"])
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
    if _gone(b):
        raise AppError(410, "battle.claim_gone", "戰利品已經消失")     # owner 12-02: bundles too
    it = b.bundles[i]
    if it["kind"] in ("coin", "gem") and it["amount"]:               # owner 12-02: straight into the wallet (an empty bag: nothing); eggs: the inventory proposal
        pbl.award_many(db, p.id, [(it["kind"], it["amount"], "battle_bundle", f"battle:{b.id}:b{i}")])
    b.opened = [*b.opened, i]
    BattleRepo(db).save(b)
    return view(db, b)


def view(db, b: Battle) -> dict:
    """What the battle screen needs. Owner 12-02 (security): before the end nothing of the result leaves the server —
    no won, no timeline, no after-values; only each side's stamina at this moment (stamina_now), computed here.
    After the end: the result with MY maid's four new values; the foe maid's never (another player's)."""
    now, rules = now_ms(), setting.for_player(db, "battle_rules", b.player_id)
    over = b.ends_at <= now
    out = {"id": str(b.id), "kind": b.kind, "me": b.me, "foe": b.foe, "prefer": b.prefer, "place": _place(db, b),
           "starts_at": b.started_at, "full_ms": b.full_ms, "ends_at": b.ends_at,
           "skip_gems_per_min": int(rules["skip_gems_per_min"]), "background": _background(db, b), "offer": _offer(db, b)}
    f = min(1.0, max(0.0, (now - b.started_at) / max(1, b.full_ms)))   # 0..1 of the clock
    out["stamina_now"] = {"me": _stamina_at(b, "me", f), "foe": _stamina_at(b, "foe", f)}   # 搜寶 too (owner 12-02: like a sortie); its foe has no stats
    if over:
        out["result"] = {"won": b.won, "rewards": b.rewards, "bundles": b.bundles, "opened": b.opened, "pick": _pick(db, b),
                         "claim_until": b.claim_until, "claimed": b.claimed_at is not None or b.kind == "raid", "after": b.me_after}   # a raid's coins are in the wallet already
    else:
        out["result"] = None
    return out


def _stamina_at(b: Battle, side: str, f: float) -> float:
    """One side's stamina at clock share f: from her start to her after-value along the fight's uneven curve. A rift
    and old fights (no after-values) keep their start stamina."""
    start = float(((b.me if side == "me" else b.foe).get("stats") or {}).get("stamina", {}).get("value") or 0)
    aft = b.me_after if side == "me" else b.foe_after
    if not aft:
        return start
    return round(start + (float(aft["stamina"]) - start) * _curve(b.seed, side, max(1, b.rounds), f), 1)


def _offer(db, b: Battle) -> dict | None:
    """The hire card under the result (owner 12-01), while the offer is open."""
    if b.ends_at > now_ms():
        return None
    o = MaidRepo(db).offer_of_battle(b.id)
    return maid_life.offer_view(db, player.get(db, b.player_id), o) if o and o.status == "open" and o.expires_at > now_ms() else None


# ---------- the admin 對戰 page ----------

def admin_simulate(db, a: dict, b: dict, prefer: str | None, n: int) -> dict:
    """n fights with the current rules: win rate, mean rounds, mean stamina left, and one sample timeline."""
    rules = setting.get(db, "battle_rules")
    runs = [simulate(rules, a, b, prefer, s) for s in range(1, n + 1)]
    return {"n": n, "win_rate": sum(r["won"] for r in runs) / n, "rounds": sum(r["rounds"] for r in runs) / n,
            "left_a": sum(r["timeline"][-1][1] for r in runs) / n, "left_b": sum(r["timeline"][-1][2] for r in runs) / n,
            "sample": runs[0]["timeline"]}


def admin_stat_test(db, a: dict, b: dict, prefer: str | None, seed: int, formulas: dict | None) -> dict:
    """The admin 對戰 page's formula tester (owner 12-02): one fight between a and b ({stat: {value, max}}) with the
    saved rules, or with `formulas` in their place (not saved), and both sides' four values after."""
    rules = dict(setting.get(db, "battle_rules"))
    if formulas is not None:
        check_rules({"stat_formula": formulas})
        rules["stat_formula"] = formulas
    num = lambda side: {k: float((side.get(k) or {}).get("value") or 0) for k in STATS}   # noqa: E731
    f = simulate(rules, num(a), num(b), prefer, seed)
    return {"won": f["won"], "rounds": f["rounds"],
            "a_after": after(rules, a, b, f["won"], f["rounds"], prefer, f["timeline"][-1][1]),
            "b_after": after(rules, b, a, not f["won"], f["rounds"], prefer, f["timeline"][-1][2])}


def admin_list(db, limit: int, player_id: uuid.UUID | None) -> list[dict]:
    """Newest fights first."""
    return [{"id": str(b.id), "player_id": str(b.player_id), "me": b.me.get("name"), "foe": {k: b.foe.get(k) for k in ("kind", "name")},
             "era": b.era_code, "event": b.event_id, "prefer": b.prefer, "fee": b.fee, "won": b.won, "rounds": b.rounds,
             "started_at": b.started_at, "ends_at": b.ends_at, "skipped": b.skipped, "credited_at": b.credited_at,
             "claim_until": b.claim_until, "claimed_at": b.claimed_at, "me_after": b.me_after, "foe_after": b.foe_after,
             "rewards": b.rewards, "opened": b.opened, "timeline": b.timeline} for b in BattleRepo(db).recent(limit, player_id)]


# ---------- helpers ----------

def _mine(db, p, battle_id: uuid.UUID) -> Battle:
    b = BattleRepo(db).get(battle_id)
    if b is None or p is None or b.player_id != p.id:
        raise AppError(404, "battle.none", "沒有這場戰鬥")
    return b


def _pick(db, b: Battle) -> int:
    return int(setting.for_era(db, "battle_rewards", b.era_code)["bundles"]["pick"]) if b.won else 0   # the fight's era (owner 12-05)


def _release(db, b: Battle) -> bool:
    """Owner 12-05 (A): an Attack's held coins leave escrow once: to me when I won and claim in time, else back to the foe.
    True = they went to me. Nothing held / already released: False, nothing moves."""
    rw = b.rewards or {}
    if not rw.get("payer") or rw.get("released"):
        return False
    mine = bool(b.won) and not _gone(b)                              # won and still in time
    to = b.player_id if mine else uuid.UUID(rw["payer"])
    pbl.transfer(db, ("escrow", str(b.id)), ("player", to), "coin", int(rw["held"]),
                 "attack_payout" if mine else "attack_refund", f"battle:{b.id}:release")   # a retry writes nothing
    b.rewards = {**rw, "released": now_ms(), "to": str(to)}          # a new dict: the JSON column sees the change
    BattleRepo(db).save(b)
    return mine


def release_due(db) -> int:
    """Owner 12-05: held coins of ended Attacks that will never be claimed (lost, or the 領取 deadline passed) go back to the
    foe. Run on every Go! and fight read, so nothing stays held."""
    n = 0
    for b in BattleRepo(db).held_open(now_ms()):
        if not b.won:
            n += _release(db, b) is False                            # lost: back to the foe
        else:
            mins = setting.for_player(db, "battle_rules", b.player_id).get("claim_minutes")
            if mins and b.ends_at + int(float(mins) * 60_000) <= now_ms():
                b.claim_until = b.claim_until or b.ends_at + int(float(mins) * 60_000)
                n += _release(db, b) is False                        # the deadline passed: back to the foe
    return n


def _credit(db, p, b: Battle) -> None:
    """The fight's settlement, once. A raid: raid.settle + her stats. A sortie (owner 12-02): coins, gems and bundles wait for
    領取 until claim_until; the maids' four stats change at once (both sides when the foe is another player's maid)."""
    if b.kind == "raid":
        from controller import raid                                  # here: raid imports this module
        raid.settle(db, b)                                           # the coins: victim's wallet -> mine
        _apply_stats(db, b)                                          # owner 12-02: her four stats change after every game
    else:
        mins = setting.for_player(db, "battle_rules", p.id).get("claim_minutes")  # owner 12-02: 領取 within X minutes; unset = no deadline
        b.claim_until = b.ends_at + int(float(mins) * 60_000) if mins else None   # fixed now: a later change of X does not touch it
        _apply_stats(db, b)
        if not b.won:
            _release(db, b)                                          # owner 12-05: I lost: the foe's held coins go back
    b.credited_at = now_ms()
    BattleRepo(db).save(b)
    if b.kind == "attack":
        maid_life.offer_after_win(db, p, b)                          # owner 12-01: maybe a maid asks to be hired


def _apply_stats(db, b: Battle) -> None:
    """Owner 12-02: every game changes the maids' four stats by the formula; applied as (after - before) to what each
    has now. The foe maid's owner hears "maids" (no numbers). A rift never changes."""
    foe_maid = b.foe.get("kind") == "maid" and b.foe.get("player_id")   # another player's maid (0055: her owner is in foe)
    for st, aft, pid, mid in ((b.me, b.me_after, b.player_id, b.maid_id),
                              (b.foe, b.foe_after, uuid.UUID(b.foe["player_id"]) if foe_maid else None,
                               b.foe.get("id") if foe_maid else None)):   # (player_id, maid_id) of each side
        if not mid:
            continue
        before = {k: float((st["stats"].get(k) or {}).get("value") or 0) for k in STATS}
        if aft:
            change = {k: aft[k] - before[k] for k in STATS}
        elif pid == b.player_id and mid == b.maid_id:
            change = {"stamina": b.timeline[-1][1] - before["stamina"]}   # a fight from before 0044: stamina as before
        else:
            continue
        mine = pid == b.player_id and mid == b.maid_id                # my maid (else the foe player's maid)
        kind = ("raid_result" if b.kind == "raid" else "sortie_result") if mine else "attacked"   # owner 12-05: 女僕履歷
        info = {"won": bool(b.won) if mine else not b.won, "era": b.era_code, "event": b.event_id, "fee": b.fee if mine else None,
                "foe": ((b.foe.get("name") or {}).get("zh_tw") or b.foe.get("owner")) if mine else ((b.me.get("name") or {}).get("zh_tw")),
                "attack": bool((b.rewards or {}).get("payer")) or b.foe.get("kind") == "maid"}
        if b.kind == "raid" and mine:
            info["stolen"] = int(b.stolen or 0)                      # coins taken from the victim
        owner = maid_state.apply_change(db, pid, mid, change, kind, info, b.id)   # this player's version of her
        if owner and owner != b.player_id:
            live.to_player(owner, "maids")                           # the defender's game reads her maids again


def _foe(db, p, era: str | None, d: dict | None, event: str | None, rift_id: str | None = None, rift_level: int | None = None) -> dict:
    """The other side. An Event (era.json given): ONLY its rift — page 3's rift_id, else one of the event's (owner 12-05).
    ⚔ Attack (no era.json): a maid of another player (an NPC player or a person; owner 12-01)."""
    if d is None:                                                    # Attack: players only
        for _ in range(5):                                           # a few players: one may have no maid with a picture yet
            o = PlayerRepo(db).random_other(p.id)
            team = [m for m in maid_life.staff(db, o) if m["image"] and not m["training"]] if o else []
            if team:
                m = random.choice(team)
                return {"kind": "maid", "id": m["id"], "player_id": str(o.id),   # (player_id, maid_id): her owner's version
                        "name": m["name"], "image": m["image"], "owner": player.nickname(db, o), "owner_picture": o.picture_url,
                        "pose": maid_life.pic_of(db, o.id, m["id"], POSE["foe"]), "stats": {k: dict(m["stats"][k]) for k in STATS}}
        raise AppError(404, "battle.no_foe", "現在找不到對手")
    rf = scene.rift(db, p, era, d, event, rift_id, rift_level)       # the event's rift at page 3's level
    if rf is None:
        raise AppError(404, "battle.no_foe", "現在找不到對手")
    st = _rift_stats(d, rf["id"])                                     # owner 12-02: era.json, never changed by fights
    if st is None:
        raise AppError(404, "battle.no_foe", "現在找不到對手")         # a rift without stats in era.json cannot fight
    return {"kind": "rift", "id": rf["id"], "name": rf["name"], "image": rf["image"], "pose": rf["pose"], "level": rf["level"],
            "stats": {k: {"value": st[k], "max": None, "level": rf["level"]} for k in STATS}}   # no max: the screen shows the number


def _rift_stats(d: dict | None, rift_id: str | None) -> dict | None:
    """universe.rift.list[].stats of this rift: all four numbers, or None."""
    x = next((y for y in (((d or {}).get("universe") or {}).get("rift") or {}).get("list") or [] if y.get("id") == rift_id), None)
    st = (x or {}).get("stats") or {}
    return {k: st[k] for k in STATS} if all(isinstance(st.get(k), (int, float)) for k in STATS) else None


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
