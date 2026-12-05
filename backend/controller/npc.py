"""NPC players (owner 12-01): players with kind npc. Same rules as people: their own maids (starting_maids), wallet,
wages, offers. Each tick (worker/npc.py -> POST /admin/npc/tick) every NPC acts by chance (setting npc_rules):
spin the slot, send a maid on a sortie, raid, hire an offered maid, train. They go through the SAME
controllers a person's taps go through, so they never break a rule a person must keep.
Every DB read / write: PlayerRepo and the controllers below (no sqlalchemy here)."""
import random                                                        # chances
import uuid                                                          # ids

from controller import battle, maid_life, pbl, player, raid, setting, slot   # the same steps a person takes
from helper.errors import AppError                                   # a step refused (short of coins, busy ...)
from helper.time import now_ms                                       # clocks
from model.player import Player, PlayerRepo                          # NPC rows
from uuid_utils.compat import uuid7                                  # ids


def create(db, n: int) -> dict:
    """n new NPC players: a random nickname (xxx9999, as people), npc_rules.start_coins, starting maids."""
    rr, out = setting.get(db, "npc_rules"), []
    for _ in range(n):
        p = PlayerRepo(db).add(Player(id=uuid7(), kind="npc"))
        player.nickname(db, p)
        if rr["start_coins"]:
            pbl.award_many(db, p.id, [("coin", int(rr["start_coins"]), "npc_start", f"npc:{p.id}:start")])
        maid_life.starting(db, p, rr["era"])                       # owner 12-01: start maids when entering an era
        out.append(str(p.id))
    return {"created": out}


def tick(db) -> dict:
    """One round: when npc_rules.on, every NPC tries each action with its chance. Refusals are normal (no coins, a fight
    running, no target) and only counted."""
    rr = setting.get(db, "npc_rules")
    if not rr.get("on"):
        return {"on": False}
    done: dict = {}
    for p in PlayerRepo(db).npcs():
        for name, step in (("look", _look), ("spin", _spin), ("hire", _hire),
                           ("train", _train), ("sortie", _sortie), ("raid", _raid)):
            if name != "look" and random.random() >= rr["p"][name]:
                continue
            try:
                step(db, p, rr)
                done[name] = done.get(name, 0) + 1
            except AppError as e:
                done[f"{name}:{e.code}"] = done.get(f"{name}:{e.code}", 0) + 1
    return {"on": True, "done": done}


def _look(db, p, rr) -> None:
    """As a person opening the game: an ended fight is credited, its rewards collected and its bundles opened (random picks)."""
    b = battle.current(db, p)
    res = (b or {}).get("result")
    if res and not res["claimed"] and (res["rewards"].get("coin") or res["rewards"].get("gem")) and b["kind"] == "attack":
        battle.claim(db, p, uuid.UUID(b["id"]))                      # owner 12-02: rewards wait for 領取; an NPC collects at once
    if res and res["pick"] > len(res["opened"]):
        closed = [i for i in range(len(res["bundles"])) if i not in res["opened"]]
        for i in random.sample(closed, res["pick"] - len(res["opened"])):
            battle.open_bundle(db, p, uuid.UUID(b["id"]), i)


def _spin(db, p, rr) -> None:
    slot.spin(db, p.id, 1, uuid.uuid4().hex)                         # the lowest bet; spins refill by time as for people


def _hire(db, p, rr) -> None:
    from model.maid import MaidRepo
    for o in MaidRepo(db).offers_open(p.id, now_ms()):
        maid_life.accept(db, p, o.id) if random.random() < rr["p_accept"] else maid_life.decline(db, p, o.id)


def _train(db, p, rr) -> None:
    free = [m for m in maid_life.staff(db, p) if not m["training"] and not m["busy"]]
    if free:
        mid = random.choice(free)["id"]                              # her maid_id (0055: text)
        for stat in random.sample(maid_life.TRAINABLE, 3):           # owner 12-05: a class is for one stat; one with classes left
            try:
                maid_life.train(db, p, mid, stat)
                return
            except AppError as e:
                if e.code != "maid.train_limit":
                    raise


def _sortie(db, p, rr) -> None:
    """A published event of npc_rules.era at random, the maid with the most stamina."""
    from controller import era as era_c
    d = era_c.get_data(db, rr["era"]) or {}                          # NPC players play in npc_rules.era
    evs = [e["id"] for st in d.get("sites") or [] for e in st.get("events") or [] if e.get("status") == "published"]
    place = (rr["era"], random.choice(evs)) if evs else None
    team = [m for m in maid_life.staff(db, p) if not m["training"]]
    if place and team:
        best = max(team, key=lambda m: m["stats"]["stamina"]["value"] or 0)
        battle.start(db, p, best["id"], *place)


def _raid(db, p, rr) -> None:
    team = [m for m in maid_life.staff(db, p) if not m["training"]]
    if team:
        raid.start(db, p, max(team, key=lambda m: m["stats"]["stamina"]["value"] or 0)["id"])   # the game picks the victim


def admin_list(db) -> list[dict]:
    """The NPC page: nickname, maids, wallet."""
    out = []
    for p in PlayerRepo(db).npcs():
        bal = {x["kind"]: x["balance"] for x in pbl.balances(db, p.id)["balances"]}
        out.append({"id": str(p.id), "nickname": p.nickname, "maids": len(maid_life.staff(db, p)), "coin": bal.get("coin", 0)})
    return out
