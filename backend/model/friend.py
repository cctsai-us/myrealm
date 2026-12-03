"""遊戲內好友 (owner 12-02, migration 0043): game.friend, one row per pair. FriendRepo: every read and write of it."""
import uuid                                                          # ids
from typing import Optional                                          # nullable

from sqlalchemy import BigInteger, ForeignKey, Text, and_, func, or_, select   # column types, queries
from sqlalchemy.dialects.postgresql import UUID                      # Postgres uuid
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class Friend(IdMixin, Base):
    __tablename__ = "friend"                                         # one row per pair (either direction)
    __table_args__ = {"schema": SCHEMA}
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # who asked
    friend_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # who was asked
    status: Mapped[str] = mapped_column(Text, nullable=False)        # pending / accepted
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # the ask
    accepted_at: Mapped[Optional[int]] = mapped_column(BigInteger)   # the yes


def _mine(pid: uuid.UUID):                                           # rows where this player is either side
    return or_(Friend.player_id == pid, Friend.friend_id == pid)


class FriendRepo:
    """Every read and write of game.friend."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, row_id: uuid.UUID) -> Optional[Friend]:
        return self.db.get(Friend, row_id)                           # None when missing

    def pair(self, a: uuid.UUID, b: uuid.UUID) -> Optional[Friend]:
        """The one row of these two players, whoever asked."""
        return self.db.scalars(select(Friend).where(or_(and_(Friend.player_id == a, Friend.friend_id == b),
                                                        and_(Friend.player_id == b, Friend.friend_id == a)))).first()

    def friends_of(self, pid: uuid.UUID) -> list[Friend]:
        """My friends (accepted), newest first."""
        return list(self.db.scalars(select(Friend).where(_mine(pid), Friend.status == "accepted").order_by(Friend.accepted_at.desc())))

    def incoming(self, pid: uuid.UUID, limit: int = 100) -> list[Friend]:
        """Asks waiting for my answer, newest first."""
        return list(self.db.scalars(select(Friend).where(Friend.friend_id == pid, Friend.status == "pending")
                                    .order_by(Friend.created_at.desc()).limit(limit)))

    def outgoing(self, pid: uuid.UUID) -> list[Friend]:
        """My asks not answered yet."""
        return list(self.db.scalars(select(Friend).where(Friend.player_id == pid, Friend.status == "pending")))

    def count_friends(self, pid: uuid.UUID) -> int:
        return self.db.scalar(select(func.count()).select_from(Friend).where(_mine(pid), Friend.status == "accepted")) or 0

    def count_outgoing(self, pid: uuid.UUID) -> int:
        return self.db.scalar(select(func.count()).select_from(Friend).where(Friend.player_id == pid, Friend.status == "pending")) or 0

    def add(self, f: Friend) -> Friend:
        self.db.add(f)                                               # committed by commit()
        return f

    def delete(self, f: Friend) -> None:
        self.db.delete(f)                                            # committed by commit()

    def commit(self) -> None:
        self.db.commit()
