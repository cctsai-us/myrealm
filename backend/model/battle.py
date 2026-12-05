"""Sortie fights (owner 12-01, migration 0036): game.battle. BattleRepo holds every DB read and write of it."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, SmallInteger, Text, func, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base, IdMixin                    # uuid7 id, server-side now
from model.player import PLAYER_FK, SCHEMA                           # game.player.id, schema "game"


class Battle(IdMixin, Base):
    __tablename__ = "battle"                                         # one per sortie fight
    __table_args__ = {"schema": SCHEMA}                              # game.battle
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)   # attacker
    maid_id: Mapped[str] = mapped_column(Text, nullable=False)       # maid sent; FK (player_id, maid_id) -> player_maid (0055)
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
    claim_until: Mapped[Optional[int]] = mapped_column(BigInteger)   # 領取 deadline, unix ms; None = no deadline (0044, owner 12-02)
    claimed_at: Mapped[Optional[int]] = mapped_column(BigInteger)    # when 領取 was pressed (0044)
    me_after: Mapped[Optional[Any]] = mapped_column(JSONB)           # my maid's 4 stats after the game (stat_formula); server only
    foe_after: Mapped[Optional[Any]] = mapped_column(JSONB)          # the foe maid's 4 stats after; None for a rift
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'attack'"))   # attack / raid (0038)
    victim_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="SET NULL"))   # a raid's victim (0045)
    stolen: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=sql_text("0"))   # coins taken (set when the raid ends)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class BattleRepo:
    """Every read and write of game.battle."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def add(self, b: Battle) -> Battle:
        self.db.add(b); self.db.commit(); self.db.refresh(b)         # store it, read server defaults back
        return b

    def held_open(self, now: int, n: int = 50) -> list[Battle]:
        """Owner 12-05: ended Attack fights whose payout still sits in escrow (rewards.payer set, rewards.released not)."""
        return list(self.db.scalars(select(Battle).where(Battle.kind == "attack", Battle.ends_at <= now, Battle.claimed_at.is_(None),
                                                         Battle.rewards["payer"].astext.isnot(None), Battle.rewards["released"].astext.is_(None))
                                    .order_by(Battle.ends_at).limit(n)))

    def save(self, b: Battle) -> Battle:
        self.db.commit(); self.db.refresh(b)                         # the changed row
        return b

    def get(self, battle_id: uuid.UUID) -> Optional[Battle]:
        return self.db.get(Battle, battle_id)                        # None when missing

    def latest(self, player_id: uuid.UUID, kind: Optional[str] = None) -> Optional[Battle]:
        """The player's newest fight (running, or ended and maybe not looked at yet); kind: attack / raid only (owner 12-02)."""
        q = select(Battle).where(Battle.player_id == player_id)
        if kind:
            q = q.where(Battle.kind == kind)                         # sorties and raids are apart
        return self.db.scalars(q.order_by(Battle.started_at.desc()).limit(1)).first()

    def won_before(self, player_id: uuid.UUID, era_code: str, event_id: str, but: uuid.UUID) -> bool:
        """This player won this event in an earlier sortie (owner 12-01: only a first win counts)."""
        return bool(self.db.scalar(select(func.count()).select_from(Battle).where(
            Battle.player_id == player_id, Battle.era_code == era_code, Battle.event_id == event_id,
            Battle.kind == "attack", Battle.won.is_(True), Battle.id != but)))

    def won_events(self, player_id: uuid.UUID, era_code: str) -> int:
        """How many different events of the era this player has won (sorties)."""
        return int(self.db.scalar(select(func.count(func.distinct(Battle.event_id))).where(
            Battle.player_id == player_id, Battle.era_code == era_code, Battle.kind == "attack", Battle.won.is_(True))) or 0)

    def running(self, player_id: uuid.UUID, now: int, kind: Optional[str] = None) -> Optional[Battle]:
        """A fight still on the clock; kind: one sortie and one raid may run at the same time (owner 12-02)."""
        q = select(Battle).where(Battle.player_id == player_id, Battle.ends_at > now)
        if kind:
            q = q.where(Battle.kind == kind)
        return self.db.scalars(q.limit(1)).first()

    def running_all(self, player_id: uuid.UUID, now: int) -> list[Battle]:
        """Every fight of the player still on the clock (a sortie and a raid at most)."""
        return list(self.db.scalars(select(Battle).where(Battle.player_id == player_id, Battle.ends_at > now)))

    def unclaimed(self, player_id: uuid.UUID, now: int) -> list[Battle]:
        """我的戰場 (owner 12-02): my ended sorties not collected yet whose deadline has not passed, newest first."""
        return list(self.db.scalars(select(Battle).where(
            Battle.player_id == player_id, Battle.kind == "attack", Battle.credited_at.is_not(None), Battle.claimed_at.is_(None),
            Battle.claim_until.is_(None) | (Battle.claim_until > now)).order_by(Battle.ends_at.desc()).limit(50)))

    def recent(self, limit: int, player_id: Optional[uuid.UUID] = None) -> list[Battle]:
        """Newest first, for the admin list."""
        q = select(Battle).order_by(Battle.started_at.desc()).limit(limit)
        return list(self.db.scalars(q.where(Battle.player_id == player_id) if player_id else q))

    def ended_mine(self, player_id: uuid.UUID, limit: int) -> list[Battle]:
        """The player's fights whose clock has ended, newest first (the slot's alerts)."""
        return list(self.db.scalars(select(Battle).where(Battle.player_id == player_id, Battle.ends_at <= func.sys.now_ms())
                                    .order_by(Battle.ends_at.desc()).limit(limit)))

    def raids_on(self, player_id: uuid.UUID, limit: int) -> list[Battle]:
        """Ended raids that took coins from this player's wallet, newest first (被搜寶 alerts)."""
        return list(self.db.scalars(select(Battle).where(Battle.victim_id == player_id, Battle.kind == "raid", Battle.stolen > 0,
                                                         Battle.ends_at <= func.sys.now_ms()).order_by(Battle.ends_at.desc()).limit(limit)))

    def raid_victim(self, raider_id: uuid.UUID, min_coins: int, since: int, friend_weight: float, only_npc: bool) -> Optional[uuid.UUID]:
        """搜寶 (owner 12-02): the game picks the victim. Candidates: other active players with at least min_coins in the
        wallet who were not raided since `since` (the cooldown; never shown to players). One drawn with weights: the
        raider's friends friend_weight, everyone else 1 (weighted draw: smallest -ln(random()) / weight). None: nobody."""
        return self.db.scalar(sql_text("""
            SELECT p.id FROM game.player p
            JOIN game.point_balance b ON b.player_id = p.id AND b.kind = 'coin' AND b.balance >= :min_coins
            WHERE p.id <> :me AND p.status = 'active' AND (NOT :only_npc OR p.kind = 'npc')
              AND NOT EXISTS (SELECT 1 FROM game.battle r WHERE r.victim_id = p.id AND r.kind = 'raid' AND r.ends_at > :since)
            ORDER BY -ln(1 - random()) / CASE WHEN EXISTS (
                SELECT 1 FROM game.friend f WHERE f.status = 'accepted'
                  AND ((f.player_id = :me AND f.friend_id = p.id) OR (f.friend_id = :me AND f.player_id = p.id)))
              THEN CAST(:w AS double precision) ELSE 1.0 END
            LIMIT 1"""), {"me": raider_id, "min_coins": min_coins, "since": since, "only_npc": only_npc, "w": max(0.0001, friend_weight)})
