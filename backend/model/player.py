"""A player = one person (LINE and/or Facebook sign-in): status, locale, notification preferences, consent history and
the event log; PlayerRepo holds every DB read and write of them. Never ID numbers, address, phone, income, health,
religion, politics or IP (CLAUDE.md)."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable columns

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, SmallInteger, Text, func, or_, select   # column types, queries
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
    nickname: Mapped[Optional[str]] = mapped_column(Text)            # in-game name; else a random xxx9999 (0030, owner 11-29)
    picture_url: Mapped[Optional[str]] = mapped_column(Text)         # provider profile picture (0030)
    last_seen_at: Mapped[Optional[int]] = mapped_column(BigInteger)  # unix ms of the last request
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'active'"))   # active/suspended/left
    joined_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)       # unix ms
    last_active_at: Mapped[Optional[int]] = mapped_column(BigInteger)                              # last login
    locale: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'zh-TW'"))  # BCP 47
    notify_push: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))   # maid may push
    quiet_from_min: Mapped[Optional[int]] = mapped_column(SmallInteger)   # quiet hours start, minute of the day
    quiet_to_min: Mapped[Optional[int]] = mapped_column(SmallInteger)     # quiet hours end, minute of the day
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'human'"))   # human / npc (0039, owner 12-01)
    friend_code: Mapped[Optional[str]] = mapped_column(Text, unique=True)   # 12 letters for 好友碼; empty until first needed (0043, owner 12-02)
    tester_since: Mapped[Optional[int]] = mapped_column(BigInteger)  # 測試員: ticked at (ms); NULL = normal player (0046, owner 12-02)
    sim: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # 模擬玩家: plays with sim_settings (0049, owner 12-03)


class PlayerIdentity(Base):
    __tablename__ = "player_identity"                                # one row per sign-in account (0064)
    __table_args__ = {"schema": SCHEMA}                              # game.player_identity
    provider: Mapped[str] = mapped_column(Text, primary_key=True)    # line / google / facebook / threads / apple
    sub: Mapped[str] = mapped_column(Text, primary_key=True)         # the provider's user id
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class PlayerConsent(IdMixin, Base):
    """Append-only: the current state of a kind is its latest row."""
    __tablename__ = "player_consent"                                 # was member_consent (0012)
    __table_args__ = (Index("ix_player_consent_player_id_kind_at", "player_id", "kind", "at"), {"schema": SCHEMA})   # latest per kind
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # terms, privacy, push ...
    version: Mapped[str] = mapped_column(Text, nullable=False)       # version of the text agreed to
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)   # false = withdrawn
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class PlayerLog(IdMixin, Base):
    __tablename__ = "player_log"                                     # login and behavior log (0019: was player_event)
    __table_args__ = (Index("ix_player_log_player_id_at", "player_id", "at"),     # one player's log
                      Index("ix_player_log_kind_at", "kind", "at"), {"schema": SCHEMA})   # by player, by kind
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # deleted with the player
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # login, page_view ...
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # <= 4 KB


class PlayerRepo:
    """Every read and write of game.player, game.player_consent and game.player_log."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, player_id: uuid.UUID) -> Optional[Player]:
        return self.db.get(Player, player_id)                        # None when missing

    def search(self, q: Optional[str], status: Optional[str], limit: int, offset: int) -> tuple[list[Player], int]:
        s = select(Player)                                           # every player
        if q:                                                        # name part, or an exact id / LINE sub / Facebook id
            conds = [Player.display_name.ilike(f"%{q}%"), Player.line_user_id == q, Player.facebook_user_id == q]
            try:
                conds.append(Player.id == uuid.UUID(q))              # a pasted player id
            except ValueError:
                pass                                                 # not an id
            s = s.where(or_(*conds))
        if status:
            s = s.where(Player.status == status)                     # active / suspended / left
        total = self.db.scalar(select(func.count()).select_from(s.subquery()))   # for paging
        rows = self.db.scalars(s.order_by(Player.joined_at.desc(), Player.id.desc()).limit(limit).offset(offset)).all()   # newest first
        return list(rows), total

    def last_device(self, player_id: uuid.UUID) -> Optional[str]:
        """The os of the player's latest logged action that carried one (web, ios, android)."""
        return self.db.scalar(select(PlayerLog.detail["os"].astext).where(PlayerLog.player_id == player_id,
                              PlayerLog.detail.has_key("os")).order_by(PlayerLog.at.desc()).limit(1))

    def upsert_sign_in(self, provider: str, sub: str, name: Optional[str], now: int, picture: Optional[str] = None) -> Player:
        """Find the player by (provider, sub) or create one; refresh name / picture / last_seen; commit; read back."""
        pid = self.db.scalars(select(PlayerIdentity.player_id).where(
            PlayerIdentity.provider == provider, PlayerIdentity.sub == sub)).first()   # known account?
        if pid is None:                                              # first sign-in: new player + its account
            new = uuid7()                                            # the new player's id
            self.db.execute(insert(Player).values(id=new, display_name=name, picture_url=picture, last_seen_at=now,
                            **({"line_user_id": sub} if provider == "line" else {})))   # old column until 0065
            got = self.db.execute(insert(PlayerIdentity).values(provider=provider, sub=sub, player_id=new)
                                  .on_conflict_do_nothing().returning(PlayerIdentity.player_id)).scalar()   # race-free
            if got is None:                                          # another request made it first
                self.db.rollback()                                   # drop our extra player
                return self.upsert_sign_in(provider, sub, name, now, picture)   # take theirs
            pid = new                                                # ours
        p = self.db.get(Player, pid)                                 # the row
        p.last_seen_at, p.updated_at = now, now                      # seen now
        if name: p.display_name = name                               # keep old name if none
        if picture: p.picture_url = picture                          # keep old picture if none
        self.db.commit()                                             # one sign-in per call
        self.db.refresh(p)                                           # DB values
        return p                                                     # signed-in player

    def nickname_taken(self, nick: str) -> bool:
        return self.db.scalars(select(Player.id).where(Player.nickname == nick)).first() is not None

    def set_nickname(self, p: Player, nick: str) -> None:
        p.nickname = nick
        self.db.commit()

    def by_code(self, code: str) -> Optional[Player]:
        return self.db.scalars(select(Player).where(Player.friend_code == code)).first()   # None: no such code

    def set_friend_code(self, p: Player, code: str) -> None:
        p.friend_code = code                                          # kept for good
        self.db.commit()

    def random_other(self, player_id) -> Optional[Player]:
        """One active player other than this one, at random."""
        q = select(Player).where(Player.status == "active")
        if player_id is not None:
            q = q.where(Player.id != player_id)
        return self.db.scalars(q.order_by(func.random()).limit(1)).first()

    def npcs(self) -> list[Player]:
        """Active NPC players, oldest first (the NPC worker's list)."""
        return list(self.db.scalars(select(Player).where(Player.kind == "npc", Player.status == "active").order_by(Player.joined_at)))

    def active_ids(self) -> list[uuid.UUID]:
        """Every active player's id, people and NPCs (the daily wage run)."""
        return list(self.db.scalars(select(Player.id).where(Player.status == "active")))

    def add(self, p: Player) -> Player:
        self.db.add(p)                                               # new row
        self.db.commit()                                             # saved
        self.db.refresh(p)                                           # joined_at / status from the DB
        return p                                                     # what the DB holds

    def update(self, p: Player, changes: dict) -> Player:
        for k, v in changes.items():                                 # only the given fields
            setattr(p, k, v)                                         # set on the row
        self.db.commit()                                             # DB checks run here too
        self.db.refresh(p)                                           # what the DB holds
        return p                                                     # updated player

    def log_login(self, p: Player, detail: dict, now: int) -> None:
        p.last_active_at = now                                       # last login
        self.db.add(PlayerLog(id=uuid7(), player_id=p.id, kind="login", detail=detail, at=now))   # the event
        self.db.commit()                                             # both at once

    def logs(self, player_id: uuid.UUID, kind: Optional[str], before: Optional[int], limit: int) -> list[PlayerLog]:
        """One player's log, newest first; kind = exact kind or a prefix ending in '*'; before = older than this ms."""
        s = select(PlayerLog).where(PlayerLog.player_id == player_id)
        if kind:
            s = s.where(PlayerLog.kind.like(kind[:-1] + "%") if kind.endswith("*") else PlayerLog.kind == kind)
        if before:
            s = s.where(PlayerLog.at < before)
        return list(self.db.scalars(s.order_by(PlayerLog.at.desc(), PlayerLog.id.desc()).limit(min(max(limit, 1), 200))))

    def kinds(self, player_id: uuid.UUID) -> list[tuple[str, int]]:
        """The log kinds this player has, with counts (for the filter)."""
        return list(self.db.execute(select(PlayerLog.kind, func.count()).where(PlayerLog.player_id == player_id)
                                    .group_by(PlayerLog.kind).order_by(PlayerLog.kind)).all())

    def add_logs(self, rows: list[PlayerLog]) -> None:
        self.db.add_all(rows)                                        # all or nothing
        self.db.commit()                                             # one commit

    def consents(self, player_id: uuid.UUID) -> list[PlayerConsent]:
        return list(self.db.scalars(select(PlayerConsent).where(PlayerConsent.player_id == player_id)   # this player
                                    .order_by(PlayerConsent.at)))   # oldest first: the last one wins

    def add_consent(self, c: PlayerConsent) -> None:
        self.db.add(c)                                               # append-only
        self.db.commit()                                             # saved
