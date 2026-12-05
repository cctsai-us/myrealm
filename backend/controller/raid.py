"""搜寶 (owner 12-02): played like a sortie. The player picks a maid and taps Go!; the GAME picks the victim (another
player with coins, not raided lately; the raider's friends weighted by raid_rules.victim_weights.friend). The raider
never picks anyone and never learns about the cooldown. No fight, never lost: when the clock ends the maid comes back
with coins taken from the victim's wallet (the only vault, owner 12-02). How many: raid_rules.formula (admin), from the
victim's wallet then, the vault's defence (raid_rules.defense, the same for everyone until safes exist) and the maid's
four stats. Her four stats change by battle_rules.stat_formula, as after a sortie. Stored in game.battle (kind raid),
so the battle screen, the clock and the ⚔ ring work the same; nothing of the result is sent before the end.
Every DB read / write: BattleRepo, pbl, maid_state (no sqlalchemy here)."""
import random                                                        # the fight's seed (the stamina curve)
import uuid                                                          # ids

from controller import fees, live, maid_life, maid_log, pbl, player, setting   # 女僕履歷 (owner 12-05); fee formula, hints, my maids, ledger, nicknames, settings
from helper import formula                                           # raid_rules.formula
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.battle import Battle, BattleRepo                          # the record (kind raid)
from model.era import EraRepo                                         # a random event: F for the raid fee

STATS = ("strength", "intelligence", "endurance", "stamina")         # her four stats
NAMES = {"coins", "D", "S", "I", "E", "T", "S_max", "I_max", "E_max", "T_max"}   # what raid_rules.formula may use


def check_rules(value: dict) -> None:
    """400 when raid_rules.formula is not a valid formula (setting PUT)."""
    expr = (value or {}).get("formula")
    if expr not in (None, ""):
        formula.check(expr, NAMES)


def take(rr: dict, stats: dict, coins: int) -> int:
    """The rule (pure, no DB): coins taken = raid_rules.formula, kept within 0..coins. stats: {stat: {value, max}}.
    No formula yet: 0 (the owner sets it on the admin 對戰 page)."""
    if not rr.get("formula"):
        return 0
    v = {"coins": float(coins), "D": float(rr.get("defense") or 0)}  # the victim's wallet now, the vault's defence
    for k, c in zip(STATS, ("S", "I", "E", "T")):
        v[c] = float((stats.get(k) or {}).get("value") or 0)
        v[c + "_max"] = float((stats.get(k) or {}).get("max") or v[c])
    return int(max(0, min(coins, round(formula.evaluate(rr["formula"], v)))))


def start(db, p, maid_id: str) -> dict:
    """Go (raid): pays one raid (🗝), the game picks the victim, the clock starts (raid_rules.minutes). Her four stats
    after the game are decided now (stat_formula) and stored on the server only; the coins move at the end (settle)."""
    if p is None:
        raise AppError(401, "player.none", "請先登入")
    rr, now = setting.for_player(db, "raid_rules", p.id), now_ms()   # owner 12-03: a tester's own values
    repo = BattleRepo(db)
    if repo.running(p.id, now, "raid"):                              # owner 12-02: a sortie never blocks a raid
        raise AppError(409, "battle.running", "目前的戰鬥還沒結束")
    m = maid_life.usable(db, p, maid_id)                             # mine, here, not in class (404 / 409)
    if (m["stats"]["stamina"]["value"] or 0) <= 0:
        raise AppError(409, "maid.tired", "這位女僕體力不足")
    only_npc = p.kind == "npc" and not (setting.get(db, "npc_rules", None) or {}).get("raid_people")   # NPCs rob NPCs unless allowed
    w = float(((rr.get("victim_weights") or {}).get("friend")) or 1)   # owner 12-02: friends more likely; unset = 1
    vid = repo.raid_victim(p.id, int(rr["min_coins"]), now - int(float(rr["cooldown_hours"]) * 3_600_000), w, only_npc)
    if vid is None:
        raise AppError(404, "raid.none", "現在沒有可以搜寶的對象")
    o = player.get(db, vid)
    full = int(float(rr["minutes"]) * 60_000)                        # read before paying: a missing setting costs nothing
    place = EraRepo(db).random_event()                               # F for a raid: a random event's era.json fee (owner 12-03)
    F = int(place[2].mission_fee or 0) if place else 0
    fee = fees.fee(setting.get(db, "activity_rules", None), "raid",
                   {k: m["stats"][k]["value"] or 0 for k in STATS}, {}, F) or 0   # no foe yet (guards: later); no formula: free, as now
    key = uuid.uuid4().hex                                           # this raid's ledger keys
    pbl.award_many(db, p.id, [("raid", -1, "raid_start", f"raid:{key}:use")] +
                   ([("coin", -fee, "raid_fee", f"raid:{key}:fee")] if fee else []))   # 409 points.insufficient when short
    from controller import battle                                    # here: battle imports this module
    mine = {"name": m["name"], "image": m["image"], "pose": maid_life.pic_of(db, p.id, maid_id, battle.POSE["me"]), "stats": {k: m["stats"][k] for k in STATS}}
    nick = player.nickname(db, o)
    foe = {"kind": "player", "id": str(vid), "owner": nick, "owner_id": str(vid), "name": {k: nick for k in ("zh_tw", "zh_cn", "ja", "en")},
           "image": o.picture_url, "pose": None, "stats": {}}      # the victim: picture + nickname only, never coins
    me_after = battle.after(setting.get(db, "battle_rules"), mine["stats"], {}, True, 1, None, float(m["stats"]["stamina"]["value"] or 0))
    b = repo.add(Battle(player_id=p.id, maid_id=maid_id, fee=fee, me=mine, foe=foe, seed=random.randrange(1, 2**62),
                        won=True, rounds=1, timeline=[], rewards={"coin": 0, "gem": 0, "egg": 0}, bundles=[], started_at=now,
                        full_ms=full, ends_at=now + full, kind="raid", victim_id=vid, me_after=me_after))
    maid_log.record_now(db, p.id, maid_id, "raid", data={"fee": fee, "victim": nick}, ref=b.id)   # owner 12-05: 女僕履歷
    return battle.view(db, b)


def settle(db, b: Battle) -> None:
    """The clock ended: the coins taken now (formula on the victim's wallet at this moment) leave the victim's wallet
    and enter the raider's, once (idempotent keys). The victim's game hears "alerts" and "coins" (the top bar)."""
    if b.victim_id is None or b.stolen:
        return
    rr = setting.get(db, "raid_rules")
    have = next((x["balance"] for x in pbl.balances(db, b.victim_id)["balances"] if x["kind"] == "coin"), 0)
    n = take(rr, b.me["stats"], have)
    if n > 0:
        pbl.transfer(db, ("player", b.victim_id), ("player", b.player_id), "coin", n, "raid", f"raid:{b.id}")   # owner 12-04: one transfer, victim -> me; a retry writes nothing new
    b.stolen, b.rewards = n, {"coin": n, "gem": 0, "egg": 0}        # the result shows 偷到 n
    BattleRepo(db).save(b)
    if n > 0:
        live.to_player(b.victim_id, "alerts")                        # 某某搜了你的金庫
        live.to_player(b.victim_id, "coins")                         # the top bar reads the wallet again


def admin_test(db, stats: dict, coins: int, rr: dict | None) -> dict:
    """The admin 對戰 page's 搜寶 tester: coins taken for these stats and this wallet, with the saved raid_rules or
    with `rr` in their place (not saved)."""
    r = dict(setting.get(db, "raid_rules"))
    if rr is not None:
        check_rules(rr)
        r.update(rr)
    return {"take": take(r, stats, coins)}
