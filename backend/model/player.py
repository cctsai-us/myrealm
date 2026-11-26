"""A player = one person (LINE and/or Facebook sign-in): status, locale, notification preferences, consent history and
the event log; PlayerRepo holds every DB read and write of them. Never ID numbers, address, phone, income, health,
religion, politics or IP (CLAUDE.md)."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable columns

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, SmallInteger, Text, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID, insert       # Postgres types, INSERT ... ON CONFLICT
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session
from uuid_utils.compat import uuid7                                  # time-ordered ids, as yoii

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin        # uuid7 id + created_at/updated_at (ms)

SCHEMA = "game"                                                      # every table in a schema, as yoii
PLAYER_FK = "game.player.id"                                         # what consent and event rows point at


class Player(IdMixin, AuditMixin, Base):
    __tablename__ = "player"                                         # one per person
    __table_args__ = {"schema": SCHEMA}                              # game.player
    line_user_id: Mapped[Optional[str]] = mapped_column(Text, unique=True)          # LINE "sub"; empty for Facebook-only
    facebook_user_id: Mapped[Optional[str]] = mapped_column(Text, unique=True)      # Facebook user id; empty for LINE-only
    display_name: Mapped[Optional[str]] = mapped_column(Text)        # name from the sign-in provider
    last_seen_at: Mapped[Optional[int]] = mapped_column(BigInteger)  # unix ms of the last request
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'active'"))   # active/suspended/left
    joined_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)       # unix ms
    last_active_at: Mapped[Optional[int]] = mapped_column(BigInteger)                              # last login
    locale: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'zh-TW'"))  # BCP 47
    notify_push: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))   # maid may push
    quiet_from_min: Mapped[Optional[int]] = mapped_column(SmallInteger)   # quiet hours start, minute of the day
    quiet_to_min: Mapped[Optional[int]] = mapped_column(SmallInteger)     # quiet hours end, minute of the day


class PlayerConsent(IdMixin, Base):
    """Append-only: the current state of a kind is its latest row."""
    __tablename__ = "player_consent"                                 # was member_consent (0012)
    __table_args__ = (Index("ix_player_consent_player_id_kind_at", "player_id", "kind", "at"), {"schema": SCHEMA})   # latest per kind
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # terms, privacy, push ...
    version: Mapped[str] = mapped_column(Text, nullable=False)       # version of the text agreed to
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)   # false = withdrawn
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class PlayerEvent(IdMixin, Base):
    __tablename__ = "player_event"                                   # login and behavior log
    __table_args__ = (Index("ix_player_event_player_id_at", "player_id", "at"),     # one player's log
                      Index("ix_player_event_kind_at", "kind", "at"), {"schema": SCHEMA})   # by player, by kind
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # login, page_view ...
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # <= 4 KB


class PlayerRepo:
    """Every read and write of game.player, game.player_consent and game.player_event."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, player_id: uuid.UUID) -> Optional[Player]:
        return self.db.get(Player, player_id)                        # None when missing

    def upsert_sign_in(self, line_user_id: str, name: Optional[str], now: int) -> Player:
        """Create or refresh in one statement (two first requests at once never collide); commit; read back."""
        stmt = insert(Player).values(id=uuid7(), line_user_id=line_user_id, display_name=name, last_seen_at=now)   # new row
        stmt = stmt.on_conflict_do_update(                           # already there: refresh name + last_seen
            index_elements=[Player.line_user_id],                    # matched by the LINE id
            set_={"last_seen_at": now, "updated_at": now, **({"display_name": name} if name else {})})   # keep old name if none
        pid = self.db.execute(stmt.returning(Player.id)).scalar_one()   # race-free
        self.db.commit()                                             # one sign-in per call
        p = self.db.get(Player, pid)                                 # the row
        self.db.refresh(p)                                           # DB values (created_at)
        return p                                                     # signed-in player

    def update(self, p: Player, changes: dict) -> Player:
        for k, v in changes.items():                                 # only the given fields
            setattr(p, k, v)                                         # set on the row
        self.db.commit()                                             # DB checks run here too
        self.db.refresh(p)                                           # what the DB holds
        return p                                                     # updated player

    def log_login(self, p: Player, detail: dict, now: int) -> None:
        p.last_active_at = now                                       # last login
        self.db.add(PlayerEvent(id=uuid7(), player_id=p.id, kind="login", detail=detail, at=now))   # the event
        self.db.commit()                                             # both at once

    def add_events(self, rows: list[PlayerEvent]) -> None:
        self.db.add_all(rows)                                        # all or nothing
        self.db.commit()                                             # one commit

    def consents(self, player_id: uuid.UUID) -> list[PlayerConsent]:
        return list(self.db.scalars(select(PlayerConsent).where(PlayerConsent.player_id == player_id)   # this player
                                    .order_by(PlayerConsent.at)))   # oldest first: the last one wins

    def add_consent(self, c: PlayerConsent) -> None:
        self.db.add(c)                                               # append-only
        self.db.commit()                                             # saved
