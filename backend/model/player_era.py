"""Each player's picture set per era (owner 11-30, migration 0035): game.player_era.k = which of the era's X picture
sets this player sees for its maids and rifts. Rifts, their events and levels are the same for everyone (era.json).
PlayerEraRepo holds every DB read and write of it."""
import uuid                                                          # ids
from typing import Optional                                          # nullable results

from sqlalchemy import BigInteger, ForeignKey, SmallInteger, Text, select   # column types, queries
from sqlalchemy.dialects.postgresql import UUID                      # Postgres uuid
from sqlalchemy.exc import IntegrityError                            # a second request stored it first
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now in ms
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class PlayerEra(IdMixin, Base):
    __tablename__ = "player_era"                                     # one row per player per era
    __table_args__ = {"schema": SCHEMA}                              # game.player_era
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    era_code: Mapped[str] = mapped_column(Text, nullable=False)      # honnoji_1582
    k: Mapped[int] = mapped_column(SmallInteger, nullable=False)     # picture set 1..X (setting era_image_sets)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class PlayerEraRepo:
    """Every read and write of game.player_era."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, player_id: uuid.UUID, era_code: str) -> Optional[PlayerEra]:
        """This player's set for the era; None = not drawn yet."""
        return self.db.scalars(select(PlayerEra).where(PlayerEra.player_id == player_id, PlayerEra.era_code == era_code)).first()

    def add(self, player_id: uuid.UUID, era_code: str, k: int) -> PlayerEra:
        """Store k; when another request stored one first, keep and return that one."""
        self.db.add(PlayerEra(player_id=player_id, era_code=era_code, k=k))   # the picture set
        try:
            self.db.commit()                                         # stored
        except IntegrityError:
            self.db.rollback()                                       # unique player + era: already there
        return self.get(player_id, era_code)                         # what the DB holds

    def set_k(self, player_id: uuid.UUID, era_code: str, k: int) -> None:
        """Admin (owner 12-02): set this player's picture set for the era, row made if missing; staged, the caller commits."""
        pe = self.get(player_id, era_code)
        if pe is None:
            self.db.add(PlayerEra(player_id=player_id, era_code=era_code, k=k))   # never entered: new row
        else:
            pe.k = k                                                 # change her set
