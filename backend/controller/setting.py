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


def view(s) -> dict:                                                 # moved here from router/admin.py
    return {"key": s.key, "value": s.value, "note": s.note, "updated_at": s.updated_at}


def all_views(db) -> list[dict]:
    return [view(s) for s in SettingRepo(db).all()]


def one_view(db, key: str) -> dict:
    s = SettingRepo(db).get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")      # same code and message as before
    return view(s)


def put(db, key: str, value: Any, note: str | None) -> dict:
    return view(SettingRepo(db).put(key, value, note, now_ms()))


def delete(db, key: str) -> None:
    r = SettingRepo(db)
    s = r.get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")
    r.delete(s)
