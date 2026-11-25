"""Members on top of game.player (status, locale, notification preferences), consent history and the event log.
Never ID numbers, address, phone, income, health, religion, politics or IP (CLAUDE.md)."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, SmallInteger, Text
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin

SCHEMA = "game"
PLAYER_FK = "game.player.id"


class Member(AuditMixin, Base):
    __tablename__ = "member"
    __table_args__ = {"schema": SCHEMA}
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"),
                                                 primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'active'"))   # active/suspended/left
    joined_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    last_active_at: Mapped[Optional[int]] = mapped_column(BigInteger)       # last login (fresh LINE token)
    locale: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'zh-TW'"))
    notify_push: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    quiet_from_min: Mapped[Optional[int]] = mapped_column(SmallInteger)     # minute of the day
    quiet_to_min: Mapped[Optional[int]] = mapped_column(SmallInteger)


class MemberConsent(IdMixin, Base):
    """Append-only: the current state of a kind is its latest row."""
    __tablename__ = "member_consent"
    __table_args__ = (Index("ix_member_consent_player_id_kind_at", "player_id", "kind", "at"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(Text, nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class PlayerEvent(IdMixin, Base):
    __tablename__ = "player_event"
    __table_args__ = (Index("ix_player_event_player_id_at", "player_id", "at"),
                      Index("ix_player_event_kind_at", "kind", "at"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))
