"""game.maid_log (owner 12-05, migration 0069): everything that happens to a player's maid, one row each. MaidLogRepo
holds every DB read and write of it."""
from __future__ import annotations                                   # annotations as text (the Repo has a method named list)
import uuid                                                          # ids
from typing import Any, Optional                                     # JSON columns, nullable values

from sqlalchemy import BigInteger, ForeignKey, Text, func, select    # column types, queries
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class MaidLog(IdMixin, Base):
    __tablename__ = "maid_log"                                       # one row per thing that happened to her
    __table_args__ = {"schema": SCHEMA}                              # game.maid_log
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # her player
    maid_id: Mapped[str] = mapped_column(Text, nullable=False)       # her maid_id
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # joined, sortie, sortie_result, ... (controller/maid_log.KINDS)
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, default=dict)   # what happened
    stats_before: Mapped[Optional[Any]] = mapped_column(JSONB)       # four stats + level before (when they changed)
    stats_after: Mapped[Optional[Any]] = mapped_column(JSONB)        # and after
    ref: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))   # the battle / ledger row
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class MaidLogRepo:
    """Every read and write of game.maid_log."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def add(self, row: MaidLog) -> None:
        self.db.add(row)                                             # staged: committed with the caller's change

    def list(self, player_id: uuid.UUID, maid_id: str, kinds: list[str] | None, before: Optional[int], n: int) -> list[MaidLog]:
        """Her history newest first; kinds: only these; before: older than this ms (the next page)."""
        q = select(MaidLog).where(MaidLog.player_id == player_id, MaidLog.maid_id == maid_id)
        if kinds:
            q = q.where(MaidLog.kind.in_(kinds))
        if before is not None:
            q = q.where(MaidLog.at < before)
        return list(self.db.scalars(q.order_by(MaidLog.at.desc(), MaidLog.id.desc()).limit(n)))

    def count(self, player_id: uuid.UUID, maid_id: str, kinds: list[str], start: int, end: int) -> int:
        """Her rows of these kinds with start <= at < end (owner 12-05: N for the bonus)."""
        q = select(func.count()).select_from(MaidLog).where(MaidLog.player_id == player_id, MaidLog.maid_id == maid_id,
                                                            MaidLog.kind.in_(kinds), MaidLog.at >= start, MaidLog.at < end)
        return int(self.db.scalar(q) or 0)

    def counts(self, player_id: uuid.UUID, maid_id: str) -> dict[str, int]:
        """{kind: rows} of her history (the page's filter)."""
        q = select(MaidLog.kind, func.count()).where(MaidLog.player_id == player_id, MaidLog.maid_id == maid_id).group_by(MaidLog.kind)
        return {k: int(n) for k, n in self.db.execute(q).all()}
