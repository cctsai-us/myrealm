"""Chat messages with the maid, and editable settings (prompts and other data that must not live in code)."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Text
from sqlalchemy import text as sql_text                               # "text" is also a column name below
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import NOW_MS, Base, IdMixin

SCHEMA = "game"


class Setting(Base):
    __tablename__ = "setting"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[int] = mapped_column(BigInteger, server_default=NOW_MS, nullable=False)


class ChatMessage(IdMixin, Base):
    __tablename__ = "chat_message"
    __table_args__ = (Index("ix_chat_message_player_id_at", "player_id", "at"),
                      Index("uq_chat_message_line_message_id", "line_message_id", unique=True,
                            postgresql_where=sql_text("line_message_id IS NOT NULL")),
                      {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"), nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)     # in / out
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'stored'"))
    line_message_id: Mapped[Optional[str]] = mapped_column(Text)
    error: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[int] = mapped_column(BigInteger, server_default=NOW_MS, nullable=False)
