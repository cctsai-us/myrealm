"""經濟模擬 v2 (owner 12-03): same inputs -> same result; raid coins only move inside the crowd; no regen without
stamina_regen. No DB: the steps run on a g built from repo files (slot.json, honnoji era.json, read only)."""
import json                                                          # repo files
import random                                                        # seeds
from pathlib import Path                                             # repo files

from controller import econ_sim, npc_stats                                      # the code under test

DATA = Path(__file__).resolve().parents[1] / "data"                  # backend/data
RULES = {"rounds": 60, "minutes": 10, "base_dmg": 7, "spread": 0.15, "hit_base": 0.6, "hit_int": 0.3, "crit": 0.1,
         "crit_x": 1.5, "prefer_bonus": 0.5, "skip_gems_per_min": 1}   # test-only inputs, not the game's numbers
REWARDS = {"win": {"coin_x": 1, "gem": 1}, "lose": {"coin_x": 0}, "bundles": {"tiers": ["a"], "pick": 1,
           "items": {"a": [{"kind": "gem", "amount": 1, "weight": 1}]}}}   # test-only
RAID = {"minutes": 10, "min_coins": 1, "cooldown_hours": 0, "formula": "coins * 0.1"}   # test-only


def _g(**over) -> dict:
    """What econ_sim._game returns, from repo files; `over` replaces settings (None = unset)."""
    c, d = json.loads((DATA / "global/slot.json").read_text()), json.loads((DATA / "eras/honnoji_1582/era.json").read_text())
    u, syms = d["universe"], [s for s in c["symbols"] if s.get("active", True)]
    return {"battle_rules": RULES, "battle_rewards": REWARDS, "raid_rules": RAID, "level_stat_ranges": None, "stamina_max": 100,
            "stamina_regen": None, "maid_wage": None, "maid_bonus": None, "training_rules": None, "starting_maids": 2, "events_per_day": 6, "activity_rules": None, "npc_stat_rules": None, "unset": [], "slot": c,
            "all": {k: get(u) for k, get in npc_stats.KINDS.items()},
            "figs": [x for x in npc_stats.KINDS["fig"](u) if x.get("stats")], "n_events": sum(len(x["events"]) for x in d["sites"]),
            "offer_rules": None, "npc_rules": None, "player_level_rules": None, "shop": {},
            "events": [e for s in d["sites"] for e in s["events"] if e.get("mission_fee")], "rifts": u["rift"]["list"],
            "starters": u["starter"]["list"], "hires": u["maid"]["list"],
            "pools": [[s["id"] for s in syms for _ in range(int(s["weights"][i]))] for i in range(3)], **over}


def _play(g: dict, days: int = 2, seed: int = 1) -> list:
    """A crowd of 3 who visit 4 times a day, spend gems on skips; returns the players."""
    rnd, sc = random.Random(seed), {"id": "t", "name": {}, "visits": 4, "bet": 1, "share": 1, "gem_skip": 1}
    crowd = [econ_sim._player(rnd, sc, g) for _ in range(3)]
    for p in crowd:
        p["sortie"], p["raid"], p["coin"] = 5, 5, 1_000_000          # enough to fight and raid at once
    for h in range(days * 24):
        econ_sim._hour(rnd, h, crowd, g, {}, 0)
    return crowd


def test_same_inputs_same_result():
    a, b = _play(_g()), _play(_g())
    assert [p["tot"] for p in a] == [p["tot"] for p in b] and [p["coin"] for p in a] == [p["coin"] for p in b]


def test_raids_move_coins_inside_the_crowd():
    ps = _play(_g())
    assert sum(p["tot"]["raid"] for p in ps) == sum(p["tot"]["robbed"] for p in ps) > 0


def test_no_regen_when_unset():
    g = _g()
    m = econ_sim._maid(g["starters"][0])
    m["s"]["stamina"] = 10
    assert econ_sim._now(g, m, 100)["stamina"]["value"] == 10      # 100 hours later: still 10


def test_lost_twice_comes_back_tomorrow():
    g = _g(events_per_day=1)
    p = econ_sim._player(random.Random(1), {"id": "t", "name": {}, "visits": 1, "bet": 1, "share": 1}, g)
    p["carry"] = [g["events"][0]]                                    # lost twice yesterday
    econ_sim._today(random.Random(2), p, g)
    assert p["todo"][0] == {"e": g["events"][0], "again": True} and "mission_fee" in p["todo"][0]["e"]


def test_stats_by_rule_stay_in_their_level_range():
    """owner 12-03 (A): "rule" kinds draw every stat within level_stat_ranges at their level; "json" / unset keep era.json."""
    rng = {"stats": {k: {str(lv): [lv * 10, lv * 10 + 5] for lv in range(1, 6)} for k in ("strength", "intelligence", "endurance")}}
    g = _g(level_stat_ranges=rng, npc_stat_rules={"rift": "rule", "fig": "rule", "starter": "json"})
    gi = econ_sim._rolled(random.Random(3), g)
    assert len(gi["rifts"]) == len(g["all"]["rift"])                 # every rift, with or without era.json stats
    for x in gi["rifts"]:
        lv = int(x.get("level") or 1)
        assert all(lv * 10 <= x["stats"][k] <= lv * 10 + 5 for k in ("strength", "intelligence", "endurance"))
        assert x["stats"]["stamina"] == 100                          # no stamina range: stamina_max
    assert len(gi["figs"]) == len(g["all"]["fig"]) and all(x["stats"]["strength"] in range(40, 46) for x in gi["figs"])   # fig-maids: Lv.4
    assert gi["hires"] is g["hires"] and gi["starters"] is g["starters"]   # reg-maids never; starter "json": era.json
    g0 = _g(); assert econ_sim._rolled(random.Random(3), g0)["rifts"] is g0["rifts"]   # unset: nothing drawn
    assert g["rifts"] == _g()["rifts"]                               # g itself never changed


SC = {"id": "t", "name": {}, "visits": 4, "bet": 1, "share": 1, "gem_skip": 0}   # people for the NPC runs


def test_no_npcs_same_as_before():
    """npcs = 0: _one gives exactly what the old loop gave (people only, from hour 0)."""
    g = _g()
    people, bots, gaps = econ_sim._one(random.Random(5), g, [SC], 2, 4, 0, {}, 0)
    rnd = random.Random(5)
    old = [econ_sim._player(rnd, rnd.choices([SC], [1])[0], g) for _ in range(4)]
    for h in range(48):
        econ_sim._hour(rnd, h, old, g, {}, 0)
    assert [p["tot"] for p in people] == [p["tot"] for p in old] and bots == [] and gaps == []


def test_npcs_head_start_offers_and_lines():
    """NPCs play head_start_days first (people join after), act by npc_rules.p, get offers by first wins, train."""
    tr = {"fee": "10", "hours": "1", "gain": "random(2, 6)", "max_per_level": {"1": 3}, "gems_per_hour": 0}   # owner 12-05 shape
    rr = {"tick_minutes": 60, "start_coins": 10_000_000, "p": {k: 1 for k in ("spin", "hire", "train", "sortie", "raid")},
          "p_accept": 1, "head_start_days": 3}
    g = _g(npc_rules=rr, offer_rules={"hours": 12}, training_rules=tr)
    people, bots, gaps = econ_sim._one(random.Random(2), g, [SC], 2, 3, 2, {}, 0)
    assert all(len(b["line"]) == 2 for b in bots + people)           # a line a day, from the day people join
    assert all(p["join"] == 72 for p in people) and all(b["join"] == 0 for b in bots)
    assert sum(len(b["won"]) for b in bots) > 0 and sum(len(b["maids"]) for b in bots) > 2 * 2   # first wins -> offers -> hired
    assert any(sum(m.get("classes", {}).values()) for b in bots for m in b["maids"])   # trained (owner 12-05: points, no level up)
    assert len(gaps) == 0                                            # no pause set: nothing checked


def test_pause_and_resume():
    """Paused at pause_ahead_pct or more; stays paused until resume_ahead_pct or less."""
    rr = {"pause": {"measure": "coin", "pause_ahead_pct": 30, "resume_ahead_pct": 10}}
    me = lambda c: {"coin": c, "maids": []}                          # noqa: E731
    gaps = []
    assert econ_sim._pause(rr, [me(130)], [me(100)], False, gaps) is True      # +30 %: pause
    assert econ_sim._pause(rr, [me(120)], [me(100)], True, gaps) is True       # +20 %: still paused
    assert econ_sim._pause(rr, [me(110)], [me(100)], True, gaps) is False      # +10 %: resume
    assert econ_sim._pause(rr, [me(120)], [me(100)], False, gaps) is False     # +20 % while playing: keep playing
    assert econ_sim._pause(rr, [me(50)], [me(0)], True, gaps) is True          # people at 0: state kept
    assert [round(x["ahead_pct"]) if x["ahead_pct"] is not None else None for x in gaps] == [30, 20, 10, 20, None]


def test_sim_fees_override_era_json(monkeypatch):
    """owner 12-03: econ_fee_overrides changes the SIM's event fees only; events not listed keep era.json."""
    d = json.loads((DATA / "eras/honnoji_1582/era.json").read_text())
    first = d["sites"][0]["events"][0]["id"]
    vals = {"econ_fee_overrides": {"honnoji_1582": {first: 12345}}, **{k: v for k, v in _g().items() if k in econ_sim.KEYS}}
    monkeypatch.setattr(econ_sim.setting, "get", lambda db, k, *a: vals.get(k, a[0] if a else None))
    monkeypatch.setattr(econ_sim.era_c, "get_data", lambda db, code: d)
    monkeypatch.setattr(econ_sim.slot, "cfg", lambda db: _g()["slot"])
    monkeypatch.setattr(econ_sim.shop, "items", lambda db: [])      # no 商城 in this test
    g = econ_sim._game(None, "honnoji_1582")
    fees = {e["id"]: e["mission_fee"] for e in g["events"]}
    assert fees[first] == 12345 and g["fee_overrides"] == 1
    assert all(fees[e["id"]] == e["mission_fee"] for s in d["sites"] for e in s["events"] if e["id"] != first and e.get("mission_fee"))
    assert d["sites"][0]["events"][0]["mission_fee"] != 12345        # era.json data itself unchanged


LVL = {"xp": {"spin": 1, "buy_gems": 0, "pay:TWD": 0}, "need": "10 * N", "max": 99}   # test-only: 1 point a spin, Lv.N at 10 * N


def test_no_level_rule_same_as_before():
    """player_level_rules unset: no levels, and the run is exactly what it was."""
    g = _g()
    people, _, _ = econ_sim._one(random.Random(5), g, [SC], 2, 4, 0, {}, 0)
    assert econ_sim._levels(people, 2) is None and econ_sim._xp_by_code(people, g) == {}
    assert all(p["lvl"] == [None, None] for p in people)


def test_levels_count_spins():
    """Every spin = 1 xp: each day's level = the spins so far // 10 (at least 1), as player_level.level says."""
    g = _g(player_level_rules=LVL)
    people, _, _ = econ_sim._one(random.Random(5), g, [SC], 2, 3, 0, {}, 0)
    for p in people:
        assert p["cnt"]["spin"] > 0 and p["lvl"][-1] == max(1, min(99, int(p["cnt"]["spin"] // 10)))
        assert econ_sim._counts(p)["coin_slot"] == p["tot"]["slot"]   # amounts come from the totals
    assert econ_sim._xp_by_code(people, g) == {"spin": sum(p["cnt"]["spin"] for p in people) / len(people)}
    assert econ_sim._levels(people, 2)[-1]["mean"] == sum(p["lvl"][-1] for p in people) / len(people)


def test_gem_packs_from_the_shop():
    """A scenario buys a 寶石包 twice a day at its first visit: gems in, buy_gems and pay:TWD counted; no price = no buy."""
    item = {"id": "pk", "prices": {"TWD": 500}, "gives": [{"kind": "gem", "amount": 100}], "active": True}
    g = _g(player_level_rules=LVL, shop={"pk": item})
    sc = {**SC, "gem_packs": [{"item": "pk", "per_day": 2, "currency": "TWD"}, {"item": "pk", "per_day": 1, "currency": "JPY"}]}
    p = econ_sim._player(random.Random(1), sc, g)
    econ_sim._visit(random.Random(1), 0, p, [p], g)                  # day 1, first visit
    assert p["cnt"]["buy_gems"] == 2 and p["cnt"]["pay:TWD"] == 1000 and "pay:JPY" not in p["cnt"]
    assert p["bought"] == 200 and econ_sim._counts(p)["gem_in"] == 200 + p["tot"]["gem_in"]
