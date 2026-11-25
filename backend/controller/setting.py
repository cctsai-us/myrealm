"""Read editable settings (game.setting, seeded through the admin API)."""
from typing import Any

from sqlalchemy.orm import Session

from model.chat import Setting

_MISSING = object()


def get(db: Session, key: str, default: Any = _MISSING) -> Any:
    """The setting's value; KeyError when missing and no default was given."""
    s = db.get(Setting, key)
    if s is None:
        if default is _MISSING:
            raise KeyError(f"setting {key} is missing (seed it through the admin API)")
        return default
    return s.value
