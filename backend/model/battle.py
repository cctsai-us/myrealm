"""Sortie fights (owner 12-01, migration 0036): game.battle. BattleRepo holds every DB read and write of it."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, SmallInteger, Text, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class Battle(IdMixin, Base):
    __tablename__ = "battle"                                         # one per sortie fight
    __table_args__ = {"schema": SCHEMA}                              # game.battle
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # attacker
    maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="CASCADE"), nullable=False)   # maid sent
    era_code: Mapped[Optional[str]] = mapped_column(Text)            # era.json code
    event_id: Mapped[Optional[str]] = mapped_column(Text)            # era.json event id
    prefer: Mapped[Optional[str]] = mapped_column(Text)              # the event's preferred stat
    fee: Mapped[int] = mapped_column(Integer, nullable=False)        # coins paid
    me: Mapped[Any] = mapped_column(JSONB, nullable=False)           # my side as fought
    foe: Mapped[Any] = mapped_column(JSONB, nullable=False)          # the foe as fought
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)    # random seed
    won: Mapped[bool] = mapped_column(Boolean, nullable=False)       # my side won
    rounds: Mapped[int] = mapped_column(SmallInteger, nullable=False)   # rounds fought
    timeline: Mapped[Any] = mapped_column(JSONB, nullable=False)     # [[round, me, foe]]
    rewards: Mapped[Any] = mapped_column(JSONB, nullable=False)      # {coin, gem, egg}
    bundles: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'[]'::jsonb"))   # win only
    opened: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'[]'::jsonb"))    # opened indexes
    started_at: Mapped[int] = mapped_column(BigInteger, nullable=False)   # unix ms
    full_ms: Mapped[int] = mapped_column(Integer, nullable=False)    # the whole clock
    ends_at: Mapped[int] = mapped_column(BigInteger, nullable=False)  # unix ms the result shows
    skipped: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # gems paid
    credited_at: Mapped[Optional[int]] = mapped_column(BigInteger)   # rewards in the ledger
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class BattleRepo:
    """Every read and write of game.battle."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def add(self, b: Battle) -> Battle:
        self.db.add(b); self.db.commit(); self.db.refresh(b)         # store it, read server defaults back
        return b

    def save(self, b: Battle) -> Battle:
        self.db.commit(); self.db.refresh(b)                         # the changed row
        return b

    def get(self, battle_id: uuid.UUID) -> Optional[Battle]:
        return self.db.get(Battle, battle_id)                        # None when missing

    def latest(self, player_id: uuid.UUID) -> Optional[Battle]:
        """The player's newest fight (running, or ended and maybe not looked at yet)."""
        return self.db.scalars(select(Battle).where(Battle.player_id == player_id).order_by(Battle.started_at.desc()).limit(1)).first()

    def running(self, player_id: uuid.UUID, now: int) -> Optional[Battle]:
        """A fight still on the clock: a player has one at a time (owner 12-01)."""
        return self.db.scalars(select(Battle).where(Battle.player_id == player_id, Battle.ends_at > now).limit(1)).first()

    def recent(self, limit: int, player_id: Optional[uuid.UUID] = None) -> list[Battle]:
        """Newest first, for the admin list."""
        q = select(Battle).order_by(Battle.started_at.desc()).limit(limit)
        return list(self.db.scalars(q.where(Battle.player_id == player_id) if player_id else q))
