"""Mansions (gen_personas.roll_mansion snapshots) and the lock state of each floor-plan cell."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import AuditMixin, Base, IdMixin

SCHEMA = "game"


class Mansion(IdMixin, AuditMixin, Base):
    __tablename__ = "mansion"
    __table_args__ = {"schema": SCHEMA}
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"),
                                                 nullable=False, unique=True)
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # 名稱・編號
    name: Mapped[str] = mapped_column(Text, nullable=False)
    number: Mapped[str] = mapped_column(Text, nullable=False)
    destination_id: Mapped[str] = mapped_column(Text, nullable=False)
    style_id: Mapped[str] = mapped_column(Text, nullable=False)
    coastal: Mapped[bool] = mapped_column(Boolean, nullable=False)
    traits_version: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False)
    rooms: Mapped[Any] = mapped_column(JSONB, nullable=False)
    floor_plan: Mapped[Any] = mapped_column(JSONB, nullable=False)


class MansionRoom(Base):
    __tablename__ = "mansion_room"
    __table_args__ = (UniqueConstraint("mansion_id", "slot"), {"schema": SCHEMA})
    mansion_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.mansion.id", ondelete="CASCADE"), primary_key=True)
    room: Mapped[str] = mapped_column(Text, primary_key=True)
    floor: Mapped[str] = mapped_column(Text, nullable=False)
    slot: Mapped[str] = mapped_column(Text, nullable=False)
    zh: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'locked'"))
    unlocked_at: Mapped[Optional[int]] = mapped_column(BigInteger)
