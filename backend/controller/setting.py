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
    (a dict: only the keys given); everyone else the normal value. The only place that knows testers."""
    from controller import player                                    # here: player imports this module
    v = get(db, key, default)                                        # the normal value
    if not player.tester_since(db, pid):                             # a normal player: the normal value
        return v
    t = (get(db, "tester_settings", None) or {}).get(key)            # the testers' value for this key, if any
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
    if key == "slot_fixed_spins":                                    # owner 12-02: 指定結果, checked against slot.json
        from controller import slot                                  # here: slot reads settings
        slot.check_fixed(db, value)


def put(db, key: str, value: Any, note: str | None) -> dict:
    _check(db, key, value)
    if key == "tester_settings":                                     # owner 12-03: each tester value is checked like the normal one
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
