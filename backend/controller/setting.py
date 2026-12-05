"""Editable settings (game.setting, seeded through the admin API). All DB access through model.setting.SettingRepo."""
from typing import Any

from helper.errors import AppError
from helper.time import now_ms
from model.setting import SettingRepo                                   # Repo only; no sqlalchemy here

_MISSING = object()


def get(db, key: str, default: Any = _MISSING) -> Any:
    """The setting's value; KeyError when missing and no default was given."""
    s = SettingRepo(db).get(key)
    if s is None:
        if default is _MISSING:
            raise KeyError(f"setting {key} is missing (seed it through the admin API)")
        return default
    return s.value


def for_player(db, key: str, pid, default: Any = _MISSING) -> Any:
    """Owner 12-03: the value this player plays with. A tester gets tester_settings[key] over the normal value
    (a dict: only the keys given), a 模擬玩家 sim_settings[key]; everyone else the normal value. The only place that
    knows testers."""
    return _tester(db, key, pid, get(db, key, default))               # the normal value, a tester's own on top


def for_era(db, key: str, era: str | None, pid=None, default: Any = _MISSING) -> Any:
    """Owner 12-05: rules by era (templates/era/rules.json). This era's era.json rules[key]; not set there = the shared
    setting (沿用共用值); a tester's own values on top as for_player."""
    from controller import era as era_c                              # here: era imports settings
    v = (((era_c.get_data(db, era) or {}).get("rules") or {}).get(key)) if era else None   # the DB copy of the era's era.json
    if v is None:
        v = get(db, key, default)                                    # not set for this era: the shared value
    return _tester(db, key, pid, v) if pid is not None else v


def _tester(db, key: str, pid, v: Any) -> Any:
    """v as this player plays it: a tester's tester_settings[key] (a 模擬玩家 sim_settings[key]) over v."""
    from controller import player                                    # here: player imports this module
    if not player.tester_since(db, pid):                             # a normal player: the normal value
        return v
    which = "sim_settings" if player.is_sim(db, pid) else "tester_settings"   # owner 12-03: 模擬玩家 have their own set
    t = (get(db, which, None) or {}).get(key)                        # that set's value for this key, if any
    if t is None:                                                    # not set for testers: the normal value
        return v
    return {**v, **t} if isinstance(v, dict) and isinstance(t, dict) else t   # a dict: only the keys given


def view(s) -> dict:                                                # moved here from router/admin.py
    return {"key": s.key, "value": s.value, "note": s.note, "updated_at": s.updated_at}


def all_views(db) -> list[dict]:
    return [view(s) for s in SettingRepo(db).all()]


def one_view(db, key: str) -> dict:
    s = SettingRepo(db).get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")      # same code and message as before
    return view(s)


def _check(db, key: str, value: Any) -> None:
    """Refuse a bad value before it is stored (400)."""
    if key == "battle_rules":                                        # owner 12-02: a bad stat formula is refused, never stored
        from controller import battle                                # here: battle reads settings
        battle.check_rules(value)
    if key == "raid_rules":                                          # owner 12-02: a bad 搜寶 formula too
        from controller import raid                                  # here: raid reads settings
        raid.check_rules(value)
    if key == "attack_rules":                                        # owner 12-05: Attack X, payout multipliers + odds
        from controller import fees                                  # pure: no settings read
        fees.check_attack(value)
    if key in ("maid_wage", "maid_bonus"):                          # owner 12-05: wage of Lv, bonus of N (fights the day before)
        from controller import maid_life                             # here: maid_life reads settings
        maid_life.check_pay(key, value)
    if key == "training_rules":                                      # owner 12-05: fee / hours / gain formulas of Lv, max classes per level
        from controller import maid_life                             # here: maid_life reads settings
        maid_life.check_training(value)
    if key == "stamina_regen":                                       # owner 12-05: minutes to full = formula of M T Lv
        from controller import maid_state                            # here: maid_state reads settings
        maid_state.check_regen(value)
    if key == "activity_rules":                                      # owner 12-03: a bad fee formula is refused, never stored
        from controller import fees                                  # pure: no settings read
        fees.check(value)
    if key == "econ_fee_overrides":                                  # owner 12-03: SIM-only fees {era: {event id: coins >= 0}}
        ok = isinstance(value, dict) and all(isinstance(ev, dict) and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0
                                                                           for x in ev.values()) for ev in value.values())
        if not ok:
            raise AppError(400, "econ.fee_overrides", "econ_fee_overrides 要是 {時代: {Event id: 0 以上的整數}}")
    if key == "npc_stat_rules":                                      # owner 12-03: where NPC characters' stats come from
        from controller import npc_stats                             # pure: no settings read
        npc_stats.check_stat_rules(value)
    if key == "npc_rules":                                           # owner 12-03: head start + pause / resume
        from controller import npc_stats
        npc_stats.check_npc_rules(value)
    if key == "player_level_rules":                                  # owner 12-04: 玩家等級 xp + curve
        from controller import player_level                          # pure: no settings read
        player_level.check(value)
    if key == "slot_fixed_spins":                                    # owner 12-02: 指定結果, checked against slot.json
        from controller import slot                                  # here: slot reads settings
        slot.check_fixed(db, value)


def put(db, key: str, value: Any, note: str | None) -> dict:
    _check(db, key, value)
    if key in ("tester_settings", "sim_settings"):                   # owner 12-03: each value is checked like the normal one
        for k, tv in (value or {}).items():                          # e.g. battle_rules, raid_rules, slot_fixed_spins
            nv = get(db, k, None)                                    # the normal value it goes over
            put_check = {**nv, **tv} if isinstance(nv, dict) and isinstance(tv, dict) else tv   # what a tester would get
            _check(db, k, put_check)                                 # the same checks as the normal value
    out = view(SettingRepo(db).put(key, value, note, now_ms()))
    _changed(key)
    return out


def _changed(key: str) -> None:
    """即時推播 (owner 12-02): every open game hears that this setting (a screen is "screen.<code>") changed."""
    from controller import live                                      # here: live reads settings (live_rules)
    live.to_all("setting", {"key": key})


def delete(db, key: str) -> None:
    r = SettingRepo(db)
    s = r.get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")
    r.delete(s)
    _changed(key)                                                    # 即時推播
