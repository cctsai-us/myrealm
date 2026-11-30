"""Editable settings (prompts, limits and other data that must not live in code): game.setting.
SettingRepo holds every DB read and write of it."""                  # moved from model/chat.py, unchanged
from typing import Any, Optional                                     # JSON value; optional note

from sqlalchemy import BigInteger, Text, select                      # column types; the list query
from sqlalchemy.dialects.postgresql import JSONB, insert             # JSON value column; upsert
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns; the request's session

from model.core.base import NOW_MS, Base                             # server-side now in ms; the one metadata

SCHEMA = "game"                                                      # same schema as before


class Setting(Base):                                                 # one row per key
    __tablename__ = "setting"                                        # same table: game.setting
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, primary_key=True)         # e.g. stamina_initial
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)        # any JSON
    note: Mapped[Optional[str]] = mapped_column(Text)                # what the setting is for
    updated_at: Mapped[int] = mapped_column(BigInteger, server_default=NOW_MS, nullable=False)  # last write, ms


class SettingRepo:
    """Every read and write of game.setting."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, key: str) -> Optional[Setting]:
        return self.db.get(Setting, key)                             # None when missing

    def all(self) -> list[Setting]:
        return list(self.db.scalars(select(Setting).order_by(Setting.key)))   # by key

    def put(self, key: str, value: Any, note: Optional[str], now: int) -> Setting:
        """Insert or replace one setting; commit; read back."""
        stmt = insert(Setting).values(key=key, value=value, note=note, updated_at=now)
        self.db.execute(stmt.on_conflict_do_update(index_elements=[Setting.key],
                                                   set_={"value": value, "note": note, "updated_at": now}))
        self.db.commit()
        s = self.db.get(Setting, key)
        self.db.refresh(s)                                           # what the DB holds
        return s

    def delete(self, s: Setting) -> None:
        self.db.delete(s)
        self.db.commit()
