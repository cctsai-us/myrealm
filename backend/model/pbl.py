"""PBL: point kinds, the append-only points ledger (balance view game.point_balance), badges, leaderboards."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, Text, UniqueConstraint, func, select, update
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID, insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from uuid_utils.compat import uuid7

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin
from model.player import Player

SCHEMA = "game"
PLAYER_FK = "game.player.id"


class PointKind(AuditMixin, Base):
    __tablename__ = "point_kind"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class PointTxn(IdMixin, Base):
    """Append-only (trigger game.point_txn_guard)."""
    __tablename__ = "point_txn"
    __table_args__ = (Index("ix_point_txn_player_id_kind_at", "player_id", "kind", "at"),
                      Index("ix_point_txn_kind_at", "kind", "at"),
                      Index("uq_point_txn_player_id_idem_key", "player_id", "idem_key", unique=True,
                            postgresql_where=sql_text("idem_key IS NOT NULL")),
                      {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, ForeignKey("game.point_kind.key"), nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    idem_key: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class Account(Base):
    """帳本 (owner 12-04, 0053): one book per holder (bank / player / maid) per point kind; balance kept in step with Entry."""
    __tablename__ = "account"
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    holder: Mapped[str] = mapped_column(Text, nullable=False)          # bank / player / maid
    holder_id: Mapped[Optional[str]] = mapped_column(Text)            # player uuid / maid_id (0054: text); None = the bank
    of_player: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))   # a maid's book: whose 分身 (0054)
    kind: Mapped[str] = mapped_column(Text, ForeignKey("game.point_kind.key"), nullable=False)
    balance: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=sql_text("0"))   # the bank may be < 0


class Entry(Base):
    """Double entry (0053, append-only): every transfer = 2 rows with the same transfer_id, one +, one -."""
    __tablename__ = "entry"
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    transfer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)   # = the point_txn row's id
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.account.id"), nullable=False)   # this side
    other_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.account.id"), nullable=False)     # the other side
    delta: Mapped[int] = mapped_column(BigInteger, nullable=False)    # + in, - out
    balance_after: Mapped[int] = mapped_column(BigInteger, nullable=False)   # this side's balance right after
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    idem_key: Mapped[Optional[str]] = mapped_column(Text)              # the player side only
    ref: Mapped[Optional[str]] = mapped_column(Text)                   # order / battle / raid id
    at: Mapped[int] = mapped_column(BigInteger, nullable=False)        # unix ms


class Badge(IdMixin, AuditMixin, Base):
    __tablename__ = "badge"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    icon_path: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class PlayerBadge(Base):
    __tablename__ = "player_badge"
    __table_args__ = (Index("ix_player_badge_badge_id", "badge_id"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), primary_key=True)
    badge_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.badge.id"), primary_key=True)
    earned_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    awarded_by: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'system'"))


class Leaderboard(IdMixin, AuditMixin, Base):
    __tablename__ = "leaderboard"
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    point_kind: Mapped[str] = mapped_column(Text, ForeignKey("game.point_kind.key"), nullable=False)
    periods: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    tz: Mapped[str] = mapped_column(Text, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("100"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class LeaderboardSnapshot(IdMixin, Base):
    __tablename__ = "leaderboard_snapshot"
    __table_args__ = (UniqueConstraint("leaderboard_id", "period", "period_key"), {"schema": SCHEMA})
    leaderboard_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.leaderboard.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(Text, nullable=False)
    period_key: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ends_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rows: Mapped[Any] = mapped_column(JSONB, nullable=False)
    taken_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


# ---------- every DB read and write of PBL (owner 12-01: "fix pbl"; controller/pbl.py keeps the rules only) ----------

class PblClash(Exception):
    """A write the DB refused (bad data, a unique key taken); `what` = the DB error type."""
    def __init__(self, what: str):
        super().__init__(what)
        self.what = what


RANK_SQL = sql_text("""
WITH s AS (                                                          -- each active player's score in the window
  SELECT t.player_id, sum(t.delta)::bigint AS score, max(t.at) AS last_at     -- points earned, last earned
  FROM game.point_txn t JOIN game.player m ON m.id = t.player_id     -- was LEFT JOIN game.member (0012 merged it)
  WHERE t.kind = :kind AND t.delta > 0 AND t.at >= :s AND t.at < :e AND m.status = 'active'   -- suspended/left off
  GROUP BY t.player_id),                                             -- one row per player
r AS (SELECT player_id, score, last_at, row_number() OVER (ORDER BY score DESC, last_at ASC, player_id) AS rank FROM s)   -- ties: earlier first
SELECT player_id, score, rank FROM r WHERE rank <= :size OR player_id = CAST(:me AS uuid) ORDER BY rank   -- top N + me
""")                                                                 # read-only ranking query


class PblRepo:
    """Point kinds, the ledger, badges, leaderboards: every query and commit."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def rollback(self) -> None:
        self.db.rollback()                                           # give up this request's pending work

    def _upsert(self, model, key_col, values: dict, update: dict) -> None:
        """INSERT ... ON CONFLICT (key) DO UPDATE, committed; PblClash when the DB refuses it."""
        try:
            self.db.execute(insert(model).values(**values).on_conflict_do_update(index_elements=[key_col], set_=update))
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise PblClash(type(e.orig).__name__) from e

    # players
    def player(self, player_id: uuid.UUID) -> Optional[Player]:
        return self.db.get(Player, player_id)                        # None when missing

    def lock_player(self, player_id: uuid.UUID) -> bool:
        """Lock the player's row for this transaction (exact balances); False when there is no such player."""
        return self.db.scalars(select(Player.id).where(Player.id == player_id).with_for_update()).first() is not None

    # point kinds
    def put_kind(self, key: str, vals: dict, now: int) -> Optional[PointKind]:
        self._upsert(PointKind, PointKind.key, {"key": key, **vals}, {**vals, "updated_at": now})
        return self.kind(key)

    def kind(self, key: str) -> Optional[PointKind]:
        return self.db.get(PointKind, key)                           # None when missing

    def kinds(self, active_only: bool) -> list[PointKind]:
        q = select(PointKind).order_by(PointKind.sort, PointKind.key)
        return list(self.db.scalars(q.where(PointKind.active) if active_only else q))

    def kind_in_use(self, key: str) -> bool:
        """Any ledger row, book or leaderboard uses this kind."""
        return (self.db.scalars(select(PointTxn.id).where(PointTxn.kind == key).limit(1)).first() is not None
                or self.db.scalars(select(Account.id).where(Account.kind == key).limit(1)).first() is not None   # a book keeps it
                or self.db.scalars(select(Leaderboard.id).where(Leaderboard.point_kind == key).limit(1)).first() is not None)

    def delete_kind(self, k: PointKind) -> None:
        self.db.delete(k); self.db.commit()

    # the ledger
    def txns_by_idem(self, player_id: uuid.UUID, keys: list[str]) -> list[PointTxn]:
        return list(self.db.scalars(select(PointTxn).where(PointTxn.player_id == player_id, PointTxn.idem_key.in_(keys))))

    def balance(self, player_id: uuid.UUID, kind: str) -> int:
        return int(self.db.scalar(select(func.coalesce(func.sum(PointTxn.delta), 0)).where(PointTxn.player_id == player_id, PointTxn.kind == kind)))

    def account(self, holder: str, holder_id, kind: str, of_player=None) -> Account:
        """This holder's book for this kind; made on first use (one per holder, 分身 and kind, uq_account).
        holder_id: a player's uuid / a maid's maid_id (stored as text); of_player: a maid's book only."""
        hid = None if holder_id is None else str(holder_id)
        self.db.execute(insert(Account).values(id=uuid7(), holder=holder, holder_id=hid, of_player=of_player, kind=kind)
                        .on_conflict_do_nothing())
        same = Account.holder_id.is_(None) if hid is None else Account.holder_id == hid   # the bank has no id
        mine = Account.of_player.is_(None) if of_player is None else Account.of_player == of_player
        return self.db.scalars(select(Account).where(Account.holder == holder, same, mine, Account.kind == kind)).one()

    def move(self, account_id, delta: int) -> int:
        """Add delta to one book, return its new balance; the row stays locked until commit. PblClash (rolled back) when
        ck_account_balance refuses it: only the bank may go below 0."""
        try:
            return int(self.db.scalar(update(Account).where(Account.id == account_id)
                                      .values(balance=Account.balance + delta).returning(Account.balance)))
        except IntegrityError as e:
            self.db.rollback()
            raise PblClash(type(e.orig).__name__) from e

    def entry_by_idem(self, account_id, key: str) -> Optional[Entry]:
        """This book's entry with this retry key (a transfer already written), or None."""
        return self.db.scalars(select(Entry).where(Entry.account_id == account_id, Entry.idem_key == key)).first()

    def entries_of(self, holder: str, holder_id, before: Optional[int], n: int) -> list:
        """Entries of every book of this holder (a maid: all her 分身), newest first: (entry, account)."""
        q = (select(Entry, Account).join(Account, Account.id == Entry.account_id)
             .where(Account.holder == holder, Account.holder_id == str(holder_id)))
        if before:
            q = q.where(Entry.at < before)                           # older than this ms (next page)
        return list(self.db.execute(q.order_by(Entry.at.desc(), Entry.id.desc()).limit(n)).all())

    def books_of(self, holder: str, holder_id) -> list[Account]:
        """Every book of this holder (a maid: each 分身's wallet, every kind)."""
        return list(self.db.scalars(select(Account).where(Account.holder == holder, Account.holder_id == str(holder_id))
                                    .order_by(Account.of_player, Account.kind)))

    # 對帳 (owner 12-04): read-only checks of the books
    def book_totals(self) -> list:
        """(kind, holder, sum of balances, books) for every kind and holder type."""
        return list(self.db.execute(select(Account.kind, Account.holder, func.sum(Account.balance), func.count())
                                    .group_by(Account.kind, Account.holder).order_by(Account.kind, Account.holder)).all())

    def book_vs_entries(self) -> list:
        """Books whose balance is not the sum of their entries: (holder, holder_id, of_player, kind, balance, entries sum)."""
        return list(self.db.execute(sql_text(
            "SELECT a.holder, a.holder_id, a.of_player, a.kind, a.balance, coalesce(sum(e.delta), 0) FROM game.account a "
            "LEFT JOIN game.entry e ON e.account_id = a.id GROUP BY a.id HAVING a.balance <> coalesce(sum(e.delta), 0)")).all())

    def book_vs_ledger(self) -> list:
        """Player books that differ from the old ledger (game.point_balance): (player_id, kind, book, ledger)."""
        return list(self.db.execute(sql_text(
            "SELECT coalesce(a.holder_id, v.player_id::text), coalesce(a.kind, v.kind), coalesce(a.balance, 0), coalesce(v.balance, 0) "
            "FROM (SELECT * FROM game.account WHERE holder = 'player') a "
            "FULL JOIN game.point_balance v ON v.player_id::text = a.holder_id AND v.kind = a.kind "
            "WHERE coalesce(a.balance, 0) <> coalesce(v.balance, 0) "
            "AND EXISTS (SELECT 1 FROM game.player p WHERE p.id::text = coalesce(a.holder_id, v.player_id::text))")).all())   # a deleted player's old ledger is gone; the book stays

    def broken_transfers(self) -> list:
        """Transfers that are not exactly 2 entries summing to 0: (transfer_id, entries, sum)."""
        return list(self.db.execute(sql_text(
            "SELECT transfer_id, count(*), sum(delta) FROM game.entry GROUP BY transfer_id "
            "HAVING count(*) <> 2 OR sum(delta) <> 0")).all())

    def add_txns(self, rows: list[PointTxn], entries: list[Entry]) -> None:
        """Write the ledger rows and their book entries in one commit; PblClash when a unique idem_key is taken meanwhile."""
        self.db.add_all(rows + entries)                              # one commit: old ledger + both book sides
        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise PblClash(type(e.orig).__name__) from e

    def ledger(self, player_id: uuid.UUID, kind: Optional[str], before: Optional[int], n: int) -> list[PointTxn]:
        s = select(PointTxn).where(PointTxn.player_id == player_id)
        if kind:
            s = s.where(PointTxn.kind == kind)
        if before:
            s = s.where(PointTxn.at < before)
        return list(self.db.scalars(s.order_by(PointTxn.at.desc(), PointTxn.id.desc()).limit(n)))

    def slot_cost(self, player_id: uuid.UUID):
        """(count, spins used, first at, last at) of slot cost rows (idem spin:<id>:cost)."""
        return self.db.execute(select(func.count(), func.coalesce(func.sum(-PointTxn.delta), 0), func.min(PointTxn.at), func.max(PointTxn.at))
                               .where(PointTxn.player_id == player_id, PointTxn.idem_key.like("spin:%:cost"))).one()

    def slot_cost_since(self, player_id: uuid.UUID, since: int) -> int:
        """How many slot cost rows (spins) this player has at or after since (ms)."""
        return int(self.db.scalar(select(func.count()).where(PointTxn.player_id == player_id, PointTxn.idem_key.like("spin:%:cost"),
                                                             PointTxn.at >= since)) or 0)

    def slot_paid(self, player_id: uuid.UUID) -> dict:
        """{kind: total} of slot payout rows (spin:<id>:pay<n>)."""
        return dict(self.db.execute(select(PointTxn.kind, func.sum(PointTxn.delta)).where(PointTxn.player_id == player_id,
                    PointTxn.idem_key.like("spin:%:pay%")).group_by(PointTxn.kind)).all())

    def sum_reasons(self, player_id: uuid.UUID, kind: str, reasons: tuple[str, ...]) -> int:
        return int(self.db.scalar(select(func.coalesce(func.sum(PointTxn.delta), 0)).where(PointTxn.player_id == player_id,
                   PointTxn.kind == kind, PointTxn.reason.in_(reasons))) or 0)

    def last_at(self, player_id: uuid.UUID, kind: str, reasons: tuple[str, ...]) -> Optional[int]:
        return self.db.scalar(select(func.max(PointTxn.at)).where(PointTxn.player_id == player_id, PointTxn.kind == kind,
                              PointTxn.reason.in_(reasons)))

    def balances(self, player_id: uuid.UUID) -> dict:
        """{kind: balance} from the view game.point_balance."""
        return dict(self.db.execute(sql_text("SELECT kind, balance FROM game.point_balance WHERE player_id = CAST(:p AS uuid)"),
                                    {"p": str(player_id)}).all())

    def recent(self, player_id: uuid.UUID, n: int) -> list[PointTxn]:
        return list(self.db.scalars(select(PointTxn).where(PointTxn.player_id == player_id).order_by(PointTxn.at.desc(), PointTxn.id.desc()).limit(n)))

    # badges
    def put_badge(self, new_id: uuid.UUID, key: str, vals: dict, now: int) -> None:
        self._upsert(Badge, Badge.key, {"id": new_id, "key": key, **vals}, {**vals, "updated_at": now})

    def badge(self, key: str) -> Optional[Badge]:
        return self.db.scalars(select(Badge).where(Badge.key == key)).first()

    def badges(self) -> list[Badge]:
        return list(self.db.scalars(select(Badge).order_by(Badge.sort, Badge.key)))

    def badge_in_use(self, badge_id: uuid.UUID) -> bool:
        return self.db.scalars(select(PlayerBadge).where(PlayerBadge.badge_id == badge_id)).first() is not None

    def give_badge(self, player_id: uuid.UUID, badge_id: uuid.UUID, reason: Optional[str], by: str, now: int) -> bool:
        """Once per player (a second award is a no-op); True when it was new."""
        res = self.db.execute(insert(PlayerBadge).values(player_id=player_id, badge_id=badge_id, reason=reason, awarded_by=by, earned_at=now)
                              .on_conflict_do_nothing(index_elements=[PlayerBadge.player_id, PlayerBadge.badge_id]))
        self.db.commit()
        return res.rowcount == 1

    def player_badge(self, player_id: uuid.UUID, badge_id: uuid.UUID) -> Optional[PlayerBadge]:
        return self.db.get(PlayerBadge, (player_id, badge_id))

    def player_badges(self, player_id: uuid.UUID) -> list[PlayerBadge]:
        return list(self.db.scalars(select(PlayerBadge).where(PlayerBadge.player_id == player_id)))

    # leaderboards
    def put_leaderboard(self, new_id: uuid.UUID, key: str, vals: dict, now: int) -> None:
        self._upsert(Leaderboard, Leaderboard.key, {"id": new_id, "key": key, **vals}, {**vals, "updated_at": now})

    def leaderboard(self, key: str) -> Optional[Leaderboard]:
        return self.db.scalars(select(Leaderboard).where(Leaderboard.key == key)).first()

    def leaderboards(self, active_only: bool) -> list[Leaderboard]:
        q = select(Leaderboard).order_by(Leaderboard.sort, Leaderboard.key)
        return list(self.db.scalars(q.where(Leaderboard.active) if active_only else q))

    def rank_rows(self, kind: str, s: int, e: int, size: int, me: Optional[uuid.UUID]) -> list:
        return self.db.execute(RANK_SQL, {"kind": kind, "s": s, "e": e, "size": size, "me": str(me) if me else None}).all()

    def snapshot(self, lb_id: uuid.UUID, period: str, period_key: str) -> Optional[LeaderboardSnapshot]:
        return self.db.scalars(select(LeaderboardSnapshot).where(LeaderboardSnapshot.leaderboard_id == lb_id,
                               LeaderboardSnapshot.period == period, LeaderboardSnapshot.period_key == period_key)).first()

    def put_snapshot(self, new_id: uuid.UUID, lb_id: uuid.UUID, period: str, period_key: str, s: int, e: int, rows: list, now: int) -> None:
        self.db.execute(insert(LeaderboardSnapshot).values(id=new_id, leaderboard_id=lb_id, period=period, period_key=period_key,
                                                           starts_at=s, ends_at=e, rows=rows, taken_at=now)
                        .on_conflict_do_update(index_elements=[LeaderboardSnapshot.leaderboard_id, LeaderboardSnapshot.period, LeaderboardSnapshot.period_key],
                                               set_={"rows": rows, "starts_at": s, "ends_at": e, "taken_at": now}))
        self.db.commit()

    def delete(self, row) -> None:
        self.db.delete(row); self.db.commit()                        # one row (badge, player badge, leaderboard)
