"""Chat messages with the maid; ChatRepo holds every DB read and write of them."""
import uuid
from typing import Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Text, select
from sqlalchemy import text as sql_text                               # "text" is also a column name below
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, Session, mapped_column

from model.core.base import NOW_MS, Base, IdMixin

SCHEMA = "game"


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


class ChatRepo:
    """Every read and write of game.chat_message."""

    def __init__(self, db: Session):
        self.db = db

    def seen(self, line_message_id: str) -> bool:
        """LINE may deliver the same event twice: True when this message id is already stored."""
        return self.db.scalars(select(ChatMessage.id).where(ChatMessage.line_message_id == line_message_id)).first() is not None

    def add(self, m: ChatMessage) -> ChatMessage:
        self.db.add(m)                                               # one message per call
        self.db.commit()
        return m

    def recent(self, player_id: uuid.UUID, n: int) -> list[ChatMessage]:
        """The last n messages, oldest first."""
        return list(self.db.scalars(select(ChatMessage).where(ChatMessage.player_id == player_id)
                                    .order_by(ChatMessage.at.desc()).limit(n)))[::-1]

    def rollback(self) -> None:
        self.db.rollback()                                           # after an error, keep the session usable
