"""Chat messages with the maid, and editable settings (prompts and other data that must not live in code);
SettingRepo / ChatRepo hold every DB read and write of them."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Text, select
from sqlalchemy import text as sql_text                               # "text" is also a column name below
from sqlalchemy.dialects.postgresql import JSONB, UUID, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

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
