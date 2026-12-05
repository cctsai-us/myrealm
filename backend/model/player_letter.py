"""The envelope's inbox (owner 12-04, migration 0063): game.player_letter, one row per letter sent to a player — kind
(event for now), which era and event, sent_at (sent ts) and clicked_at (click ts, null = unread).
PlayerLetterRepo holds every DB read and write of it."""
import uuid                                                          # ids
from typing import Optional                                          # nullable results

from sqlalchemy import BigInteger, ForeignKey, Text, func, select, tuple_   # column types, queries, (sent_at, id) order
from sqlalchemy.dialects.postgresql import UUID                      # Postgres uuid
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now in ms
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class PlayerLetter(IdMixin, Base):
    __tablename__ = "player_letter"                                  # one row per letter per player
    __table_args__ = {"schema": SCHEMA}                              # game.player_letter
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # event (other kinds later)
    era_code: Mapped[str] = mapped_column(Text, nullable=False)      # honnoji_1582
    event_id: Mapped[str] = mapped_column(Text, nullable=False)      # the event's id in era.json
    sent_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # sent ts, unix ms
    clicked_at: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)   # click ts: first open; None = unread


class PlayerLetterRepo:
    """Every read and write of game.player_letter."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def list(self, player_id: uuid.UUID, limit: int, offset: int = 0) -> list[PlayerLetter]:
        """The player's newest letters first, at most `limit`, skipping `offset` (owner 12-05: pages of the inbox)."""
        q = select(PlayerLetter).where(PlayerLetter.player_id == player_id).order_by(PlayerLetter.sent_at.desc(), PlayerLetter.id.desc())
        return list(self.db.scalars(q.offset(offset).limit(limit)))

    def neighbor(self, row: PlayerLetter, newer: bool) -> Optional[PlayerLetter]:
        """The letter just before (newer = True) or after this one in the inbox's order (newest first); None = none."""
        key, here = tuple_(PlayerLetter.sent_at, PlayerLetter.id), tuple_(row.sent_at, row.id)   # (sent ts, id): a total order
        q = select(PlayerLetter).where(PlayerLetter.player_id == row.player_id, key > here if newer else key < here)
        q = q.order_by(PlayerLetter.sent_at.asc(), PlayerLetter.id.asc()) if newer else q.order_by(PlayerLetter.sent_at.desc(), PlayerLetter.id.desc())
        return self.db.scalars(q.limit(1)).first()

    def count(self, player_id: uuid.UUID) -> int:
        """How many letters the player has ever been sent."""
        return self.db.scalar(select(func.count()).select_from(PlayerLetter).where(PlayerLetter.player_id == player_id)) or 0

    def unread(self, player_id: uuid.UUID) -> int:
        """How many of the player's letters were never opened (owner 12-05: none = no red dot on the envelope)."""
        return self.db.scalar(select(func.count()).select_from(PlayerLetter).where(PlayerLetter.player_id == player_id, PlayerLetter.clicked_at.is_(None))) or 0

    def get(self, player_id: uuid.UUID, letter_id: uuid.UUID) -> Optional[PlayerLetter]:
        """One of this player's letters; None = not theirs or no such letter."""
        return self.db.scalars(select(PlayerLetter).where(PlayerLetter.id == letter_id, PlayerLetter.player_id == player_id)).first()

    def add(self, player_id: uuid.UUID, kind: str, era_code: str, event_id: str) -> PlayerLetter:
        """Send a letter (sent_at = now, by the DB); staged, the caller commits."""
        row = PlayerLetter(player_id=player_id, kind=kind, era_code=era_code, event_id=event_id)
        self.db.add(row)                                             # staged
        return row

    def click(self, row: PlayerLetter, at_ms: int) -> None:
        """The first open only: later opens keep the first click ts; staged, the caller commits."""
        if row.clicked_at is None:
            row.clicked_at = at_ms                                   # click ts

    def commit(self) -> None:
        self.db.commit()                                             # store what was staged
