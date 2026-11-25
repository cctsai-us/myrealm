"""Generated files of maids, outfits and mansions. Immutable once approved and never deleted; only owner links may be
cut by ON DELETE SET NULL (DB trigger game.asset_guard, 0006 + 0009)."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, Text
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import AuditMixin, Base, IdMixin

SCHEMA = "game"


class Asset(IdMixin, AuditMixin, Base):
    __tablename__ = "asset"
    __table_args__ = (Index("ix_asset_maid_id", "maid_id"), Index("ix_asset_outfit_id", "outfit_id"),
                      Index("ix_asset_mansion_id", "mansion_id"), Index("ix_asset_status_created_at", "status", "created_at"),
                      {"schema": SCHEMA})
    kind: Mapped[str] = mapped_column(Text, nullable=False)        # full_body, face, outfit, exterior, floor_plan, room
    # owners: links are cut (SET NULL), never the row, when an owner is deleted; origin remembers whose it was
    maid_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="SET NULL"))
    outfit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.outfit.id", ondelete="SET NULL"))
    mansion_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.mansion.id", ondelete="SET NULL"))
    origin: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))
    path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)
    prompt: Mapped[Optional[str]] = mapped_column(Text)
    style: Mapped[Optional[str]] = mapped_column(Text)
    variant: Mapped[Optional[str]] = mapped_column(Text)
    width: Mapped[Optional[int]] = mapped_column(Integer)
    height: Mapped[Optional[int]] = mapped_column(Integer)
    gpu_job_id: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))
    review_note: Mapped[Optional[str]] = mapped_column(Text)
    reviewed_at: Mapped[Optional[int]] = mapped_column(BigInteger)
