"""PBL: points (append-only ledger per point kind), badges, leaderboards.
Catalogs (point kinds, badges, leaderboards) are data seeded through the admin API."""
from __future__ import annotations

import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from uuid_utils.compat import uuid7

from controller import mansion
from helper import period as periods
from helper.errors import AppError
from helper.time import now_ms
from model.player import Player
from model.pbl import Badge, Leaderboard, LeaderboardSnapshot, PlayerBadge, PointKind, PointTxn

RECENT = 20                                                          # ledger rows shown to the player


def _player(db: Session, player_id: uuid.UUID) -> Player:
    p = db.get(Player, player_id)
    if p is None:
        raise AppError(404, "player.not_found", "沒有這位玩家")
    return p


# ---------- point kinds ----------

def put_point_kind(db: Session, key: str, data: dict) -> PointKind:
    vals = {k: data[k] for k in ("name", "note", "active", "sort") if k in data}
    stmt = insert(PointKind).values(key=key, **vals)
    try:
        db.execute(stmt.on_conflict_do_update(index_elements=[PointKind.key], set_={**vals, "updated_at": now_ms()}))
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise AppError(400, "points.bad_kind", f"點數種類資料錯誤：{type(e.orig).__name__}") from e
    return db.get(PointKind, key)


def kind_view(k: PointKind) -> dict:
    return {"key": k.key, "name": k.name, "note": k.note, "active": k.active, "sort": k.sort}


def point_kinds(db: Session, active_only: bool = False) -> list[PointKind]:
    q = select(PointKind).order_by(PointKind.sort, PointKind.key)
    return list(db.scalars(q.where(PointKind.active) if active_only else q))


# ---------- points ledger ----------

def txn_view(t: PointTxn) -> dict:
    return {"id": str(t.id), "kind": t.kind, "delta": t.delta, "balance_after": t.balance_after, "reason": t.reason,
            "at": t.at}


def award_points(db: Session, player_id: uuid.UUID, kind: str, delta: int, reason: str,
                 idem_key: str | None = None) -> dict:
    """Append one ledger row. The player row is locked, so balance_after is exact and never negative.
    The same idem_key for the same player is stored once (a retry returns the first row)."""
    if delta == 0 or not 1 <= len(reason or "") <= 200 or (idem_key is not None and not 1 <= len(idem_key) <= 200):
        raise AppError(400, "points.bad_txn", "delta 不可為 0；reason、idem_key 必須是 1 到 200 字")
    k = db.get(PointKind, kind)
    if k is None or not k.active:
        raise AppError(404, "points.no_kind", f"沒有點數種類 {kind}")

    def existing():
        return db.scalars(select(PointTxn).where(PointTxn.player_id == player_id, PointTxn.idem_key == idem_key)).first()

    if idem_key and (t := existing()):
        return {**txn_view(t), "duplicate": True}
    if db.scalars(select(Player.id).where(Player.id == player_id).with_for_update()).first() is None:
        raise AppError(404, "player.not_found", "沒有這位玩家")
    if idem_key and (t := existing()):                               # a retry committed while we waited for the lock
        db.rollback()
        return {**txn_view(t), "duplicate": True}
    bal = db.scalar(select(func.coalesce(func.sum(PointTxn.delta), 0))
                    .where(PointTxn.player_id == player_id, PointTxn.kind == kind))
    if bal + delta < 0:
        db.rollback()
        raise AppError(409, "points.insufficient", f"{k.name}不足")
    t = PointTxn(id=uuid7(), player_id=player_id, kind=kind, delta=delta, balance_after=bal + delta, reason=reason,
                 idem_key=idem_key, at=now_ms())
    db.add(t)
    db.commit()
    return {**txn_view(t), "duplicate": False}


def award_many(db: Session, player_id: uuid.UUID, items: list[tuple[str, int, str, str]]) -> dict:
    """Several ledger rows in ONE transaction (all or nothing), e.g. a slot spin: its cost and its payouts.
    items = [(kind, delta, reason, idem_key)]; every idem_key is required. The player row is locked, every balance is
    checked (never negative) before anything is written. If the first idem_key already exists, nothing new is written and
    the rows stored with that request's keys are returned (a retry gets the original result)."""
    if not items or any(d == 0 or not k or not 1 <= len(r or "") <= 200 or not 1 <= len(i or "") <= 200 for k, d, r, i in items):
        raise AppError(400, "points.bad_txn", "每一筆都要有種類、非 0 數量、1–200 字的 reason 與 idem_key")
    for kind in {k for k, *_ in items}:
        kk = db.get(PointKind, kind)
        if kk is None or not kk.active:
            raise AppError(404, "points.no_kind", f"沒有點數種類 {kind}")
    if db.scalars(select(Player.id).where(Player.id == player_id).with_for_update()).first() is None:
        db.rollback()
        raise AppError(404, "player.not_found", "沒有這位玩家")
    keys = [i for *_, i in items]
    old = list(db.scalars(select(PointTxn).where(PointTxn.player_id == player_id, PointTxn.idem_key.in_(keys))))
    if old:                                                          # this request was already written (a retry)
        db.rollback()
        return {"duplicate": True, "rows": [txn_view(x) for x in sorted(old, key=lambda x: keys.index(x.idem_key))]}
    bal = {k: db.scalar(select(func.coalesce(func.sum(PointTxn.delta), 0)).where(PointTxn.player_id == player_id, PointTxn.kind == k))
           for k in {k for k, *_ in items}}
    rows = []
    for kind, delta, reason, idem in items:                          # in order: the cost first, then payouts
        bal[kind] += delta
        if bal[kind] < 0:
            db.rollback()
            raise AppError(409, "points.insufficient", f"{db.get(PointKind, kind).name}不足")
        rows.append(PointTxn(id=uuid7(), player_id=player_id, kind=kind, delta=delta, balance_after=bal[kind],
                             reason=reason, idem_key=idem, at=now_ms()))
    db.add_all(rows)
    try:
        db.commit()
    except IntegrityError:                                           # the same request committed meanwhile (unique idem)
        db.rollback()
        old = list(db.scalars(select(PointTxn).where(PointTxn.player_id == player_id, PointTxn.idem_key.in_(keys))))
        return {"duplicate": True, "rows": [txn_view(x) for x in sorted(old, key=lambda x: keys.index(x.idem_key))]}
    return {"duplicate": False, "rows": [txn_view(x) for x in rows]}


def ledger(db: Session, player_id: uuid.UUID, kind: str | None, before: int | None, limit: int) -> dict:
    """One player's ledger rows, newest first (admin player page); kind filter; before = older than this ms."""
    s = select(PointTxn).where(PointTxn.player_id == player_id)
    if kind:
        s = s.where(PointTxn.kind == kind)
    if before:
        s = s.where(PointTxn.at < before)
    n = min(max(limit, 1), 200)
    rows = list(db.scalars(s.order_by(PointTxn.at.desc(), PointTxn.id.desc()).limit(n)))
    return {"rows": [{**txn_view(x), "idem_key": x.idem_key} for x in rows], "next_before": rows[-1].at if len(rows) == n else None}


def slot_totals(db: Session, player_id: uuid.UUID) -> dict:
    """Slot totals of one player from point_txn: cost rows (idem spin:<id>:cost) and payout rows (spin:<id>:pay<n>)."""
    cost = db.execute(select(func.count(), func.coalesce(func.sum(-PointTxn.delta), 0), func.min(PointTxn.at), func.max(PointTxn.at))
                      .where(PointTxn.player_id == player_id, PointTxn.idem_key.like("spin:%:cost"))).one()
    paid = dict(db.execute(select(PointTxn.kind, func.sum(PointTxn.delta)).where(PointTxn.player_id == player_id,
                                                                                 PointTxn.idem_key.like("spin:%:pay%"))
                           .group_by(PointTxn.kind)).all())
    refills = db.scalar(select(func.coalesce(func.sum(PointTxn.delta), 0)).where(PointTxn.player_id == player_id, PointTxn.kind == "spin",
                                                                                PointTxn.reason.in_(("initial", "refill"))))
    return {"spins": int(cost[0]), "spins_used": int(cost[1]), "first_at": cost[2], "last_at": cost[3],
            "paid": {k: int(v) for k, v in paid.items()}, "spins_granted": int(refills or 0)}


def last_txn_at(db: Session, player_id: uuid.UUID, kind: str, reasons: tuple[str, ...]) -> int | None:
    """When the player's latest ledger row of this kind with one of these reasons was written (ms), or None."""
    return db.scalar(select(func.max(PointTxn.at)).where(PointTxn.player_id == player_id, PointTxn.kind == kind,
                                                         PointTxn.reason.in_(reasons)))


def balances(db: Session, player_id: uuid.UUID) -> dict:
    """Every active kind with the player's balance (0 when none), plus the latest ledger rows."""
    have = dict(db.execute(text("SELECT kind, balance FROM game.point_balance WHERE player_id = CAST(:p AS uuid)"),
                           {"p": str(player_id)}).all())
    recent = db.scalars(select(PointTxn).where(PointTxn.player_id == player_id)
                        .order_by(PointTxn.at.desc(), PointTxn.id.desc()).limit(RECENT))
    return {"balances": [{"kind": k.key, "name": k.name, "balance": int(have.get(k.key, 0))}
                         for k in point_kinds(db, active_only=True)],
            "recent": [txn_view(t) for t in recent]}


# ---------- badges ----------

BADGE_FIELDS = ("name", "description", "icon_path", "active", "sort")


def put_badge(db: Session, key: str, data: dict) -> Badge:
    vals = {k: data[k] for k in BADGE_FIELDS if k in data}
    stmt = insert(Badge).values(id=uuid7(), key=key, **vals)
    try:
        db.execute(stmt.on_conflict_do_update(index_elements=[Badge.key], set_={**vals, "updated_at": now_ms()}))
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise AppError(400, "badge.bad", f"徽章資料錯誤：{type(e.orig).__name__}") from e
    return _badge(db, key)


def _badge(db: Session, key: str) -> Badge:
    b = db.scalars(select(Badge).where(Badge.key == key)).first()
    if b is None:
        raise AppError(404, "badge.not_found", f"沒有徽章 {key}")
    return b


def badge_view(b: Badge) -> dict:
    return {"key": b.key, "name": b.name, "description": b.description, "icon_path": b.icon_path,
            "active": b.active, "sort": b.sort}


def badges(db: Session) -> list[Badge]:
    return list(db.scalars(select(Badge).order_by(Badge.sort, Badge.key)))


def delete_badge(db: Session, key: str) -> None:
    b = _badge(db, key)
    if db.scalars(select(PlayerBadge).where(PlayerBadge.badge_id == b.id)).first():
        raise AppError(409, "badge.in_use", "已經有人得到這個徽章，只能停用（active=false）")
    db.delete(b)
    db.commit()


def award_badge(db: Session, player_id: uuid.UUID, key: str, reason: str | None, by: str = "system") -> dict:
    """Give a badge once (a second award is a no-op)."""
    b = _badge(db, key)
    if not b.active:
        raise AppError(409, "badge.inactive", "這個徽章已停用")
    _player(db, player_id)
    res = db.execute(insert(PlayerBadge).values(player_id=player_id, badge_id=b.id, reason=reason, awarded_by=by,
                                                earned_at=now_ms())
                     .on_conflict_do_nothing(index_elements=[PlayerBadge.player_id, PlayerBadge.badge_id]))
    db.commit()
    return {"key": key, "new": res.rowcount == 1}


def revoke_badge(db: Session, player_id: uuid.UUID, key: str) -> None:
    b = _badge(db, key)
    pb = db.get(PlayerBadge, (player_id, b.id))
    if pb is None:
        raise AppError(404, "badge.not_earned", "這位玩家沒有這個徽章")
    db.delete(pb)
    db.commit()


def my_badges(db: Session, player_id: uuid.UUID) -> list[dict]:
    """Every active badge, earned or not (earned ones first)."""
    got = {pb.badge_id: pb for pb in db.scalars(select(PlayerBadge).where(PlayerBadge.player_id == player_id))}
    out = [{**badge_view(b), "earned": b.id in got, "earned_at": got[b.id].earned_at if b.id in got else None}
           for b in badges(db) if b.active or b.id in got]
    return sorted(out, key=lambda x: not x["earned"])


# ---------- leaderboards ----------

LB_FIELDS = ("name", "description", "point_kind", "periods", "tz", "size", "active", "sort")


def put_leaderboard(db: Session, key: str, data: dict) -> Leaderboard:
    vals = {k: data[k] for k in LB_FIELDS if k in data}
    if "periods" in vals and (not vals["periods"] or set(vals["periods"]) - set(periods.PERIODS)):
        raise AppError(400, "leaderboard.bad_periods", f"periods 只能是 {', '.join(periods.PERIODS)}")
    if "tz" in vals:
        try:
            ZoneInfo(vals["tz"])
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise AppError(400, "leaderboard.bad_tz", "時區錯誤") from e
    if "point_kind" in vals and db.get(PointKind, vals["point_kind"]) is None:
        raise AppError(400, "leaderboard.no_kind", f"沒有點數種類 {vals['point_kind']}")
    stmt = insert(Leaderboard).values(id=uuid7(), key=key, **vals)
    try:
        db.execute(stmt.on_conflict_do_update(index_elements=[Leaderboard.key], set_={**vals, "updated_at": now_ms()}))
        db.commit()
    except IntegrityError as e:                                      # missing fields on create, bad key, bad size
        db.rollback()
        raise AppError(400, "leaderboard.bad", f"排行榜資料錯誤：{type(e.orig).__name__}") from e
    return leaderboard(db, key)


def leaderboard(db: Session, key: str, active_only: bool = False) -> Leaderboard:
    lb = db.scalars(select(Leaderboard).where(Leaderboard.key == key)).first()
    if lb is None or (active_only and not lb.active):
        raise AppError(404, "leaderboard.not_found", f"沒有排行榜 {key}")
    return lb


def leaderboards(db: Session, active_only: bool = False) -> list[Leaderboard]:
    q = select(Leaderboard).order_by(Leaderboard.sort, Leaderboard.key)
    return list(db.scalars(q.where(Leaderboard.active) if active_only else q))


def lb_view(lb: Leaderboard) -> dict:
    return {"key": lb.key, "name": lb.name, "description": lb.description, "point_kind": lb.point_kind,
            "periods": lb.periods, "tz": lb.tz, "size": lb.size, "active": lb.active, "sort": lb.sort}


def delete_leaderboard(db: Session, key: str) -> None:
    db.delete(leaderboard(db, key))
    db.commit()


RANK_SQL = text("""
WITH s AS (                                                          -- each active player's score in the window
  SELECT t.player_id, sum(t.delta)::bigint AS score, max(t.at) AS last_at     -- points earned, last earned
  FROM game.point_txn t JOIN game.player m ON m.id = t.player_id     -- was LEFT JOIN game.member (0012 merged it)
  WHERE t.kind = :kind AND t.delta > 0 AND t.at >= :s AND t.at < :e AND m.status = 'active'   -- suspended/left off
  GROUP BY t.player_id),                                             -- one row per player
r AS (SELECT player_id, score, last_at, row_number() OVER (ORDER BY score DESC, last_at ASC, player_id) AS rank FROM s)   -- ties: earlier first
SELECT player_id, score, rank FROM r WHERE rank <= :size OR player_id = CAST(:me AS uuid) ORDER BY rank   -- top N + me
""")                                                                 # read-only ranking query


def _window(lb: Leaderboard, period: str, period_key: str | None) -> tuple[str, int, int]:
    if period not in lb.periods:
        raise AppError(404, "leaderboard.no_period", f"這個排行榜沒有 {period}")
    try:
        return periods.window(period, lb.tz, key=period_key)
    except ValueError as e:
        raise AppError(400, "leaderboard.bad_period_key", "期間格式錯誤") from e


def _compute(db: Session, lb: Leaderboard, s: int, e: int, me: uuid.UUID | None) -> list[dict]:
    """Ranked rows (top `size`, plus `me` wherever they are): score = points of the kind earned in [s, e)."""
    rows = db.execute(RANK_SQL, {"kind": lb.point_kind, "s": s, "e": e, "size": lb.size, "me": str(me) if me else None}).all()
    names = mansion.full_names(db, [r.player_id for r in rows])
    return [{"rank": r.rank, "player_id": str(r.player_id), "score": int(r.score), "mansion_name": names.get(r.player_id)}
            for r in rows]


def ranking(db: Session, key: str, period: str, period_key: str | None, me: uuid.UUID | None) -> dict:
    """One leaderboard period for a player: from its snapshot when frozen, else computed live."""
    lb = leaderboard(db, key, active_only=True)
    pkey, s, e = _window(lb, period, period_key)
    snap = db.scalars(select(LeaderboardSnapshot).where(LeaderboardSnapshot.leaderboard_id == lb.id,
                                                        LeaderboardSnapshot.period == period,
                                                        LeaderboardSnapshot.period_key == pkey)).first()
    rows = snap.rows if snap else _compute(db, lb, s, e, me)
    mine = next((r for r in rows if r["player_id"] == str(me)), None)
    public = [{"rank": r["rank"], "score": r["score"], "mansion_name": r["mansion_name"],
               "is_me": r["player_id"] == str(me)} for r in rows if r["rank"] <= lb.size]
    return {"key": lb.key, "name": lb.name, "point_kind": lb.point_kind, "period": period, "period_key": pkey,
            "starts_at": s, "ends_at": e, "frozen": snap is not None, "taken_at": snap.taken_at if snap else None,
            "rows": public, "me": {"rank": mine["rank"], "score": mine["score"]} if mine else None}


def snapshot(db: Session, key: str, period: str, period_key: str | None) -> dict:
    """Freeze one period (replaces an older snapshot of the same period)."""
    lb = leaderboard(db, key)
    pkey, s, e = _window(lb, period, period_key)
    rows = _compute(db, lb, s, e, None)
    stmt = insert(LeaderboardSnapshot).values(id=uuid7(), leaderboard_id=lb.id, period=period, period_key=pkey,
                                              starts_at=s, ends_at=e, rows=rows, taken_at=now_ms())
    db.execute(stmt.on_conflict_do_update(
        index_elements=[LeaderboardSnapshot.leaderboard_id, LeaderboardSnapshot.period, LeaderboardSnapshot.period_key],
        set_={"rows": rows, "starts_at": s, "ends_at": e, "taken_at": now_ms()}))
    db.commit()
    return {"key": key, "period": period, "period_key": pkey, "starts_at": s, "ends_at": e, "rows": rows}
