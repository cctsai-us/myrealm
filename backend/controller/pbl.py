"""PBL: points (append-only ledger per point kind), badges, leaderboards.
Catalogs (point kinds, badges, leaderboards) are data seeded through the admin API.
MVC (owner 12-01 "fix pbl"): the rules only; every DB read and write goes through model.pbl.PblRepo
(no sqlalchemy here, no db.* calls)."""
from __future__ import annotations

import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from uuid_utils.compat import uuid7

from controller import mansion
from helper import period as periods
from helper.errors import AppError
from helper.time import now_ms
from model.pbl import Badge, Entry, Leaderboard, PblClash, PblRepo, PointKind, PointTxn

RECENT = 20                                                          # ledger rows shown to the player


def _player(db, player_id: uuid.UUID):
    p = PblRepo(db).player(player_id)
    if p is None:
        raise AppError(404, "player.not_found", "沒有這位玩家")
    return p


# ---------- point kinds ----------

def put_point_kind(db, key: str, data: dict) -> PointKind:
    vals = {k: data[k] for k in ("name", "note", "active", "sort") if k in data}
    try:
        return PblRepo(db).put_kind(key, vals, now_ms())
    except PblClash as e:
        raise AppError(400, "points.bad_kind", f"點數種類資料錯誤：{e.what}") from e


def delete_point_kind(db, key: str) -> None:
    """Owner 12-01: remove a kind nobody used (no ledger row, no leaderboard); a used one can only be turned off."""
    r = PblRepo(db)
    k = r.kind(key)
    if k is None:
        raise AppError(404, "points.no_kind", f"沒有點數種類 {key}")
    if r.kind_in_use(key):
        raise AppError(409, "points.kind_in_use", "已經有帳目或排行榜用到這個點數種類，只能停用（active=false）")
    r.delete_kind(k)


def kind_view(k: PointKind) -> dict:
    return {"key": k.key, "name": k.name, "note": k.note, "active": k.active, "sort": k.sort}


def point_kinds(db, active_only: bool = False) -> list[PointKind]:
    return PblRepo(db).kinds(active_only)


# ---------- points ledger ----------

def txn_view(t: PointTxn) -> dict:
    return {"id": str(t.id), "kind": t.kind, "delta": t.delta, "balance_after": t.balance_after, "reason": t.reason,
            "at": t.at}


BANK = ("bank", None)                                                # the other side unless a caller names one (A 第 3 段)


def _acct(r, side: tuple, kind: str):
    """A side's book: ("bank", None) / ("player", player_id) / ("maid", maid_id, player_id) (owner 12-04: her 分身)."""
    return r.account(side[0], side[1], kind, side[2] if len(side) > 2 else None)


def _book(r, player_id, rows: list, others: dict | None = None) -> list:
    """Each ledger row -> one transfer of 2 entries: the player's book and the other side, transfer_id = the row's id."""
    out = []
    for i, t in enumerate(rows):
        me, ot = _acct(r, ("player", player_id), t.kind), _acct(r, (others or {}).get(i) or BANK, t.kind)
        for a, b, d in ((me, ot, t.delta), (ot, me, -t.delta)):      # one side +, the other side -
            out.append(Entry(id=uuid7(), transfer_id=t.id, account_id=a.id, other_id=b.id, delta=d, balance_after=r.move(a.id, d),
                             reason=t.reason, idem_key=t.idem_key if a is me else None, at=t.at))
    return out


def _earned(db, player_id: uuid.UUID, rows: list) -> None:
    """Owner 12-05: coins a player just earned pay her maids' debts first (maid_life.pay_debts). Called after the commit."""
    got = sum(t.delta for t in rows if t.kind == "coin" and t.delta > 0 and t.player_id == player_id)
    if got > 0:
        from controller import maid_life                             # here: maid_life uses this module
        maid_life.pay_debts(db, player_id, got)


def transfer(db, src: tuple, dst: tuple, kind: str, n: int, reason: str, idem: str) -> dict:
    """owner 12-04: n of kind from src to dst (("bank", None) / ("player", player_id) / ("maid", maid_id, player_id)) as ONE transfer, one commit (raids, wages,
    gifts). Player sides also get their old-ledger row (idem <idem>:out / <idem>:in); a retry writes nothing; the payer
    short -> 409 and nothing is written."""
    if n <= 0 or not 1 <= len(reason or "") <= 200 or not 1 <= len(idem or "") <= 190:
        raise AppError(400, "points.bad_txn", "數量要大於 0；reason 1–200 字、idem 1–190 字")
    r, tid, at = PblRepo(db), uuid7(), now_ms()
    k = r.kind(kind)
    if k is None or not k.active:
        raise AppError(404, "points.no_kind", f"沒有點數種類 {kind}")
    for pid in sorted({x[1] for x in (src, dst) if x[0] == "player"}):   # lock both players, always in id order (no deadlock)
        if not r.lock_player(pid):
            r.rollback()
            raise AppError(404, "player.not_found", "沒有這位玩家")
    a, b = _acct(r, src, kind), _acct(r, dst, kind)                  # both books (made on first use)
    if r.entry_by_idem(a.id, f"{idem}:out"):                         # already written (a retry)
        r.rollback()
        return {"duplicate": True}
    rows = []
    for side, d, key in ((src, -n, f"{idem}:out"), (dst, n, f"{idem}:in")):
        if side[0] == "player":                                      # the old ledger: players only
            bal = r.balance(side[1], kind) + d
            if bal < 0:
                r.rollback()
                raise AppError(409, "points.insufficient", f"{k.name}不足")
            rows.append(PointTxn(id=uuid7(), player_id=side[1], kind=kind, delta=d, balance_after=bal, reason=reason, idem_key=key, at=at))
    try:
        es = [Entry(id=uuid7(), transfer_id=tid, account_id=x.id, other_id=y.id, delta=d, balance_after=r.move(x.id, d),
                    reason=reason, idem_key=key, at=at) for x, y, d, key in ((a, b, -n, f"{idem}:out"), (b, a, n, f"{idem}:in"))]
    except PblClash:                                                 # a maid's book would go below 0
        raise AppError(409, "points.insufficient", f"{k.name}不足") from None
    try:
        r.add_txns(rows, es)                                         # one commit: old ledger + both book sides
    except PblClash:                                                 # the same transfer committed meanwhile
        return {"duplicate": True}
    if dst[0] == "player":
        _earned(db, dst[1], rows)                                    # owner 12-05: debts first
    return {"duplicate": False, "transfer_id": str(tid)}


def maid_entries(db, maid_id: str, before: int | None, limit: int) -> dict:
    """owner 12-04: every 分身's book of one maid, read only (the store owner's view); player_id = whose 分身."""
    n = min(max(limit, 1), 200)
    rows = PblRepo(db).entries_of("maid", maid_id, before, n)
    return {"rows": [{"player_id": str(a.of_player), "kind": a.kind, "delta": e.delta, "balance_after": e.balance_after,
                      "reason": e.reason, "at": e.at} for e, a in rows],
            "next_before": rows[-1][0].at if len(rows) == n else None}   # paging like pbl.ledger


def maid_wallets(db, maid_id: str) -> dict:
    """owner 12-04: each 分身's wallet {player_id: {kind: balance}}, read only (the store owner sees them all)."""
    out: dict = {}
    for a in PblRepo(db).books_of("maid", maid_id):
        out.setdefault(str(a.of_player), {})[a.kind] = a.balance
    return out


def award_points(db, player_id: uuid.UUID, kind: str, delta: int, reason: str,
                 idem_key: str | None = None) -> dict:
    """Append one ledger row. The player row is locked, so balance_after is exact and never negative.
    The same idem_key for the same player is stored once (a retry returns the first row)."""
    if delta == 0 or not 1 <= len(reason or "") <= 200 or (idem_key is not None and not 1 <= len(idem_key) <= 200):
        raise AppError(400, "points.bad_txn", "delta 不可為 0；reason、idem_key 必須是 1 到 200 字")
    r = PblRepo(db)
    k = r.kind(kind)
    if k is None or not k.active:
        raise AppError(404, "points.no_kind", f"沒有點數種類 {kind}")
    existing = lambda: (r.txns_by_idem(player_id, [idem_key]) or [None])[0]   # noqa: E731 - the stored row for this key
    if idem_key and (t := existing()):
        return {**txn_view(t), "duplicate": True}
    if not r.lock_player(player_id):
        raise AppError(404, "player.not_found", "沒有這位玩家")
    if idem_key and (t := existing()):                               # a retry committed while we waited for the lock
        r.rollback()
        return {**txn_view(t), "duplicate": True}
    bal = r.balance(player_id, kind)
    if bal + delta < 0:
        r.rollback()
        raise AppError(409, "points.insufficient", f"{k.name}不足")
    t = PointTxn(id=uuid7(), player_id=player_id, kind=kind, delta=delta, balance_after=bal + delta, reason=reason,
                 idem_key=idem_key, at=now_ms())
    r.add_txns([t], _book(r, player_id, [t]))                       # + both sides in the books
    _earned(db, player_id, [t])                                      # owner 12-05: debts first
    return {**txn_view(t), "duplicate": False}


def award_many(db, player_id: uuid.UUID, items: list[tuple[str, int, str, str]]) -> dict:
    """Several ledger rows in ONE transaction (all or nothing), e.g. a slot spin: its cost and its payouts.
    items = [(kind, delta, reason, idem_key)]; every idem_key is required. The player row is locked, every balance is
    checked (never negative) before anything is written. If the first idem_key already exists, nothing new is written and
    the rows stored with that request's keys are returned (a retry gets the original result)."""
    if not items or any(d == 0 or not k or not 1 <= len(rs or "") <= 200 or not 1 <= len(i or "") <= 200 for k, d, rs, i in items):
        raise AppError(400, "points.bad_txn", "每一筆都要有種類、非 0 數量、1–200 字的 reason 與 idem_key")
    r = PblRepo(db)
    names = {}
    for kind in {k for k, *_ in items}:
        kk = r.kind(kind)
        if kk is None or not kk.active:
            raise AppError(404, "points.no_kind", f"沒有點數種類 {kind}")
        names[kind] = kk.name
    if not r.lock_player(player_id):
        r.rollback()
        raise AppError(404, "player.not_found", "沒有這位玩家")
    keys = [i for *_, i in items]
    stored = lambda: {"duplicate": True, "rows": [txn_view(x) for x in sorted(r.txns_by_idem(player_id, keys), key=lambda x: keys.index(x.idem_key))]}   # noqa: E731
    if r.txns_by_idem(player_id, keys):                              # this request was already written (a retry)
        out = stored(); r.rollback()
        return out
    bal = {k: r.balance(player_id, k) for k in names}
    rows = []
    for kind, delta, reason, idem in items:                          # in order: the cost first, then payouts
        bal[kind] += delta
        if bal[kind] < 0:
            r.rollback()
            raise AppError(409, "points.insufficient", f"{names[kind]}不足")
        rows.append(PointTxn(id=uuid7(), player_id=player_id, kind=kind, delta=delta, balance_after=bal[kind],
                             reason=reason, idem_key=idem, at=now_ms()))
    try:
        r.add_txns(rows, _book(r, player_id, rows))                  # + both sides in the books
    except PblClash:                                                 # the same request committed meanwhile (unique idem)
        return stored()
    _earned(db, player_id, rows)                                     # owner 12-05: debts first
    return {"duplicate": False, "rows": [txn_view(x) for x in rows]}


def ledger(db, player_id: uuid.UUID, kind: str | None, before: int | None, limit: int) -> dict:
    """One player's ledger rows, newest first (admin player page); kind filter; before = older than this ms."""
    n = min(max(limit, 1), 200)
    rows = PblRepo(db).ledger(player_id, kind, before, n)
    return {"rows": [{**txn_view(x), "idem_key": x.idem_key} for x in rows], "next_before": rows[-1].at if len(rows) == n else None}


def slot_totals(db, player_id: uuid.UUID) -> dict:
    """Slot totals of one player from point_txn: cost rows (idem spin:<id>:cost) and payout rows (spin:<id>:pay<n>)."""
    r = PblRepo(db)
    cost = r.slot_cost(player_id)
    return {"spins": int(cost[0]), "spins_used": int(cost[1]), "first_at": cost[2], "last_at": cost[3],
            "paid": {k: int(v) for k, v in r.slot_paid(player_id).items()},
            "spins_granted": r.sum_reasons(player_id, "spin", ("initial", "refill"))}


def slot_spins_since(db, player_id: uuid.UUID, since: int) -> int:
    """Spins of one player at or after since (ms); 0 = all of them."""
    return PblRepo(db).slot_cost_since(player_id, since)


def last_txn_at(db, player_id: uuid.UUID, kind: str, reasons: tuple[str, ...]) -> int | None:
    """When the player's latest ledger row of this kind with one of these reasons was written (ms), or None."""
    return PblRepo(db).last_at(player_id, kind, reasons)


def balance(db, player_id: uuid.UUID, kind: str) -> int:
    """One kind's balance of one player (owner 12-05: can the Attack foe pay the payout)."""
    return PblRepo(db).balance(player_id, kind)


def balances(db, player_id: uuid.UUID) -> dict:
    """Every active kind with the player's balance (0 when none), plus the latest ledger rows."""
    r = PblRepo(db)
    have = r.balances(player_id)
    return {"balances": [{"kind": k.key, "name": k.name, "balance": int(have.get(k.key, 0))} for k in r.kinds(True)],
            "recent": [txn_view(t) for t in r.recent(player_id, RECENT)]}


# ---------- badges ----------

BADGE_FIELDS = ("name", "description", "icon_path", "active", "sort")


def put_badge(db, key: str, data: dict) -> Badge:
    vals = {k: data[k] for k in BADGE_FIELDS if k in data}
    try:
        PblRepo(db).put_badge(uuid7(), key, vals, now_ms())
    except PblClash as e:
        raise AppError(400, "badge.bad", f"徽章資料錯誤：{e.what}") from e
    return _badge(db, key)


def _badge(db, key: str) -> Badge:
    b = PblRepo(db).badge(key)
    if b is None:
        raise AppError(404, "badge.not_found", f"沒有徽章 {key}")
    return b


def badge_view(b: Badge) -> dict:
    return {"key": b.key, "name": b.name, "description": b.description, "icon_path": b.icon_path,
            "active": b.active, "sort": b.sort}


def badges(db) -> list[Badge]:
    return PblRepo(db).badges()


def delete_badge(db, key: str) -> None:
    b = _badge(db, key)
    r = PblRepo(db)
    if r.badge_in_use(b.id):
        raise AppError(409, "badge.in_use", "已經有人得到這個徽章，只能停用（active=false）")
    r.delete(b)


def award_badge(db, player_id: uuid.UUID, key: str, reason: str | None, by: str = "system") -> dict:
    """Give a badge once (a second award is a no-op)."""
    b = _badge(db, key)
    if not b.active:
        raise AppError(409, "badge.inactive", "這個徽章已停用")
    _player(db, player_id)
    return {"key": key, "new": PblRepo(db).give_badge(player_id, b.id, reason, by, now_ms())}


def revoke_badge(db, player_id: uuid.UUID, key: str) -> None:
    b = _badge(db, key)
    r = PblRepo(db)
    pb = r.player_badge(player_id, b.id)
    if pb is None:
        raise AppError(404, "badge.not_earned", "這位玩家沒有這個徽章")
    r.delete(pb)


def my_badges(db, player_id: uuid.UUID) -> list[dict]:
    """Every active badge, earned or not (earned ones first)."""
    got = {pb.badge_id: pb for pb in PblRepo(db).player_badges(player_id)}
    out = [{**badge_view(b), "earned": b.id in got, "earned_at": got[b.id].earned_at if b.id in got else None}
           for b in badges(db) if b.active or b.id in got]
    return sorted(out, key=lambda x: not x["earned"])


# ---------- leaderboards ----------

LB_FIELDS = ("name", "description", "point_kind", "periods", "tz", "size", "active", "sort")


def put_leaderboard(db, key: str, data: dict) -> Leaderboard:
    vals = {k: data[k] for k in LB_FIELDS if k in data}
    if "periods" in vals and (not vals["periods"] or set(vals["periods"]) - set(periods.PERIODS)):
        raise AppError(400, "leaderboard.bad_periods", f"periods 只能是 {', '.join(periods.PERIODS)}")
    if "tz" in vals:
        try:
            ZoneInfo(vals["tz"])
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise AppError(400, "leaderboard.bad_tz", "時區錯誤") from e
    if "point_kind" in vals and PblRepo(db).kind(vals["point_kind"]) is None:
        raise AppError(400, "leaderboard.no_kind", f"沒有點數種類 {vals['point_kind']}")
    try:
        PblRepo(db).put_leaderboard(uuid7(), key, vals, now_ms())
    except PblClash as e:                                            # missing fields on create, bad key, bad size
        raise AppError(400, "leaderboard.bad", f"排行榜資料錯誤：{e.what}") from e
    return leaderboard(db, key)


def leaderboard(db, key: str, active_only: bool = False) -> Leaderboard:
    lb = PblRepo(db).leaderboard(key)
    if lb is None or (active_only and not lb.active):
        raise AppError(404, "leaderboard.not_found", f"沒有排行榜 {key}")
    return lb


def leaderboards(db, active_only: bool = False) -> list[Leaderboard]:
    return PblRepo(db).leaderboards(active_only)


def lb_view(lb: Leaderboard) -> dict:
    return {"key": lb.key, "name": lb.name, "description": lb.description, "point_kind": lb.point_kind,
            "periods": lb.periods, "tz": lb.tz, "size": lb.size, "active": lb.active, "sort": lb.sort}


def delete_leaderboard(db, key: str) -> None:
    PblRepo(db).delete(leaderboard(db, key))


def _window(lb: Leaderboard, period: str, period_key: str | None) -> tuple[str, int, int]:
    if period not in lb.periods:
        raise AppError(404, "leaderboard.no_period", f"這個排行榜沒有 {period}")
    try:
        return periods.window(period, lb.tz, key=period_key)
    except ValueError as e:
        raise AppError(400, "leaderboard.bad_period_key", "期間格式錯誤") from e


def _compute(db, lb: Leaderboard, s: int, e: int, me: uuid.UUID | None) -> list[dict]:
    """Ranked rows (top `size`, plus `me` wherever they are): score = points of the kind earned in [s, e)."""
    rows = PblRepo(db).rank_rows(lb.point_kind, s, e, lb.size, me)
    names = mansion.full_names(db, [r.player_id for r in rows])
    return [{"rank": r.rank, "player_id": str(r.player_id), "score": int(r.score), "mansion_name": names.get(r.player_id)}
            for r in rows]


def ranking(db, key: str, period: str, period_key: str | None, me: uuid.UUID | None) -> dict:
    """One leaderboard period for a player: from its snapshot when frozen, else computed live."""
    lb = leaderboard(db, key, active_only=True)
    pkey, s, e = _window(lb, period, period_key)
    snap = PblRepo(db).snapshot(lb.id, period, pkey)
    rows = snap.rows if snap else _compute(db, lb, s, e, me)
    mine = next((r for r in rows if r["player_id"] == str(me)), None)
    public = [{"rank": r["rank"], "score": r["score"], "mansion_name": r["mansion_name"],
               "is_me": r["player_id"] == str(me)} for r in rows if r["rank"] <= lb.size]
    return {"key": lb.key, "name": lb.name, "point_kind": lb.point_kind, "period": period, "period_key": pkey,
            "starts_at": s, "ends_at": e, "frozen": snap is not None, "taken_at": snap.taken_at if snap else None,
            "rows": public, "me": {"rank": mine["rank"], "score": mine["score"]} if mine else None}


def snapshot(db, key: str, period: str, period_key: str | None) -> dict:
    """Freeze one period (replaces an older snapshot of the same period)."""
    lb = leaderboard(db, key)
    pkey, s, e = _window(lb, period, period_key)
    rows = _compute(db, lb, s, e, None)
    PblRepo(db).put_snapshot(uuid7(), lb.id, period, pkey, s, e, rows, now_ms())
    return {"key": key, "period": period, "period_key": pkey, "starts_at": s, "ends_at": e, "rows": rows}
