"""Saved economy simulations (0041). EconRunRepo: every read and write of game.econ_run."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable

from sqlalchemy import BigInteger, Text, select                      # column types, queries
from sqlalchemy.dialects.postgresql import JSONB                     # params, results
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now
from model.player import SCHEMA                                      # "game"


class EconRun(IdMixin, Base):
    __tablename__ = "econ_run"
    __table_args__ = {"schema": SCHEMA}
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 1-100 letters
    params: Mapped[Any] = mapped_column(JSONB, nullable=False)       # what was typed + the scenarios then
    results: Mapped[Any] = mapped_column(JSONB, nullable=False)      # what came out
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class EconRunRepo:
    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def add(self, r: EconRun) -> EconRun:
        self.db.add(r)
        self.db.commit()                                             # stored
        self.db.refresh(r)                                           # created_at from the DB
        return r

    def list(self, limit: int) -> list[EconRun]:
        """Newest first."""
        return list(self.db.scalars(select(EconRun).order_by(EconRun.created_at.desc()).limit(limit)))

    def get(self, run_id: uuid.UUID) -> Optional[EconRun]:
        return self.db.get(EconRun, run_id)                          # None when missing

    def delete(self, r: EconRun) -> None:
        """Remove one saved run (owner 12-01: the page has 刪除)."""
        self.db.delete(r)
        self.db.commit()
