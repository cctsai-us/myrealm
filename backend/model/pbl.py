"""PBL: point kinds, the append-only points ledger (balance view game.point_balance), badges, leaderboards."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin

SCHEMA = "game"
PLAYER_FK = "game.player.id"


class PointKind(AuditMixin, Base):
    __tablename__ = "point_kind"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class PointTxn(IdMixin, Base):
    """Append-only (trigger game.point_txn_guard)."""
    __tablename__ = "point_txn"
    __table_args__ = (Index("ix_point_txn_player_id_kind_at", "player_id", "kind", "at"),
                      Index("ix_point_txn_kind_at", "kind", "at"),
                      Index("uq_point_txn_player_id_idem_key", "player_id", "idem_key", unique=True,
                            postgresql_where=sql_text("idem_key IS NOT NULL")),
                      {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, ForeignKey("game.point_kind.key"), nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    idem_key: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class Badge(IdMixin, AuditMixin, Base):
    __tablename__ = "badge"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    icon_path: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class PlayerBadge(Base):
    __tablename__ = "player_badge"
    __table_args__ = (Index("ix_player_badge_badge_id", "badge_id"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), primary_key=True)
    badge_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.badge.id"), primary_key=True)
    earned_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    awarded_by: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'system'"))


class Leaderboard(IdMixin, AuditMixin, Base):
    __tablename__ = "leaderboard"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    point_kind: Mapped[str] = mapped_column(Text, ForeignKey("game.point_kind.key"), nullable=False)
    periods: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    tz: Mapped[str] = mapped_column(Text, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("100"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class LeaderboardSnapshot(IdMixin, Base):
    __tablename__ = "leaderboard_snapshot"
    __table_args__ = (UniqueConstraint("leaderboard_id", "period", "period_key"), {"schema": SCHEMA})
    leaderboard_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.leaderboard.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(Text, nullable=False)
    period_key: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ends_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rows: Mapped[Any] = mapped_column(JSONB, nullable=False)
    taken_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
