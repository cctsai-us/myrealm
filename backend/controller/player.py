"""Players: created on first sign-in, profile and preferences, consent history, login and behavior events
(doc/proposal_events.md). All DB access through model.player.PlayerRepo. Never stores ID numbers, address, phone,
income, health, religion, politics or IP."""
from __future__ import annotations                                   # type hints as text

import json                                                          # X-Client header, detail size
import re                                                            # locale format
import secrets                                                       # random nicknames
import string                                                        # their letters and digits
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import setting                                       # super_player_id: the default player of admin maid calls
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # unix ms
from model.player import Player, PlayerConsent, PlayerLog, PlayerRepo   # Repo only; no sqlalchemy here

MAX_EVENTS = 50                                                      # per POST /player/events
MAX_DETAIL = 4096                                                    # bytes of detail JSON (also a DB check)
CLIENT_KEYS = ("os", "lang", "in_client", "line_ver")                # what the page may tell us in X-Client
STATUSES = ("active", "suspended", "left")                           # also a DB check


def sign_in(db, provider: str, sub: str, name: str | None, picture: str | None = None) -> Player:   # token verified -> player
    p = PlayerRepo(db).upsert_sign_in(provider, sub, name, now_ms(), picture)   # find by (provider, sub) or create
    from controller import maid_life                                 # here: maid_life imports controllers that use this one
    maid_life.first_grant(db, p)                                     # owner 12-04: first login = her 5 maids (once)
    return p


def nickname(db, p: Player) -> str:
    """Her in-game name; never changed by the player yet: a random xxx9999 (3 lower-case letters, 4 digits), kept."""
    if p.nickname:
        return p.nickname
    r = PlayerRepo(db)
    for _ in range(50):                                              # 17.6 million names: a clash is rare
        n = "".join(secrets.choice(string.ascii_lowercase) for _ in range(3)) + "".join(secrets.choice(string.digits) for _ in range(4))
        if not r.nickname_taken(n):
            r.set_nickname(p, n)
            return n
    raise AppError(500, "player.nickname", "暱稱產生失敗")


def get(db, player_id: uuid.UUID | None, active: bool = False) -> Player:   # one player or 404; None: the super player
    if player_id is None:                                            # admin maid call without a player: setting super_player_id
        try:
            player_id = uuid.UUID(str(setting.get(db, "super_player_id")))   # set once through PUT /admin/settings
        except (KeyError, ValueError) as e:                          # not set / not a uuid: never guess
            raise AppError(400, "player.required", "請帶 player_id（super_player_id 設定不存在）") from e
    p = PlayerRepo(db).get(player_id)                                # the row
    if p is None:                                                    # no such player
        raise AppError(404, "player.not_found", "沒有這位玩家")       # same code as before
    if active and p.status != "active":                              # suspended / left: no maid calls
        raise AppError(403, "player.inactive", "這位玩家目前不能使用")
    return p                                                         # found


def create(db, display_name: str) -> Player:                         # no sign-in account: only the admin side uses this player
    return PlayerRepo(db).add(Player(id=uuid7(), display_name=display_name))   # status active by default


def client_info(header: str) -> dict:                                # X-Client JSON -> known keys only
    try:
        d = json.loads(header) if header else {}                     # optional header
    except ValueError:                                               # not JSON
        return {}                                                    # ignored
    if not isinstance(d, dict):                                      # not an object
        return {}                                                    # ignored
    return {k: (v[:40] if isinstance(v, str) else v) for k, v in d.items()
            if k in CLIENT_KEYS and isinstance(v, (str, bool, int))}   # known keys, short values


def on_login(db, p: Player, line_sub: str, line_name: str | None, client: dict) -> None:   # first use of a token
    detail = {"line_name": line_name, "sub_tail": line_sub[-4:], **client}   # never the whole LINE id
    PlayerRepo(db).log_login(p, detail, now_ms())                    # event + last_active_at


def record(db, p: Player, events: list[dict]) -> int:                # behavior events from the page, all or nothing
    if not events:                                                   # nothing sent
        return 0                                                     # nothing stored
    if len(events) > MAX_EVENTS:                                     # one batch at a time
        raise AppError(400, "events.too_many", f"一次最多 {MAX_EVENTS} 筆")
    rows = []                                                        # checked rows
    for e in events:                                                 # each event
        kind, detail = e.get("kind"), e.get("detail") or {}         # its name and facts
        if not isinstance(kind, str) or not 1 <= len(kind) <= 64:    # short name
            raise AppError(400, "events.bad_kind", "kind 必須是 1 到 64 字")
        if not isinstance(detail, dict):                             # an object
            raise AppError(400, "events.bad_detail", "detail 必須是物件")
        if len(json.dumps(detail, ensure_ascii=False).encode()) > MAX_DETAIL:   # small
            raise AppError(400, "events.detail_too_big", "detail 超過 4 KB")
        rows.append(PlayerLog(id=uuid7(), player_id=p.id, kind=kind, detail=detail))   # ready to store
    PlayerRepo(db).add_logs(rows)                                  # one commit
    return len(rows)                                                 # how many stored


def consents(db, player_id: uuid.UUID) -> dict:                      # kind -> latest {version, granted, at}
    return {c.kind: {"version": c.version, "granted": c.granted, "at": c.at}
            for c in PlayerRepo(db).consents(player_id)}             # oldest first, so the last one wins


def add_consent(db, p: Player, kind: str, version: str, granted: bool) -> dict:   # agree or withdraw
    if not 1 <= len(kind) <= 64 or not 1 <= len(version) <= 64:      # same limits as the DB
        raise AppError(400, "player.bad_consent", "kind 與 version 必須是 1 到 64 字")
    PlayerRepo(db).add_consent(PlayerConsent(id=uuid7(), player_id=p.id, kind=kind, version=version,
                                             granted=granted, at=now_ms()))   # append a row
    return consents(db, p.id)                                        # the new state


def update(db, p: Player, changes: dict) -> Player:                  # only the given fields
    for k in ("quiet_from_min", "quiet_to_min"):                     # both quiet-hour fields
        v = changes.get(k)                                           # the new value, if any
        if v is not None and not 0 <= v <= 1439:                     # minute of the day
            raise AppError(400, "player.bad_quiet", "勿擾時段必須是 0 到 1439 分")
    if "locale" in changes and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", changes["locale"] or ""):   # BCP 47
        raise AppError(400, "player.bad_locale", "語言代碼格式錯誤")
    if "status" in changes and changes["status"] not in STATUSES:   # admin only sends this
        raise AppError(400, "player.bad_status", "狀態只能是 active、suspended、left")
    return PlayerRepo(db).update(p, changes)                         # saved, read back


def tester_since(db, player_id) -> int | None:
    """測試員 (owner 12-02): when the admin ticked it (ms), None = a normal player."""
    p = PlayerRepo(db).get(player_id)
    return p.tester_since if p else None


def is_sim(db, player_id) -> bool:
    """模擬玩家 (owner 12-03): a tester made by script/e2e/sim.py; plays with sim_settings, not tester_settings."""
    p = PlayerRepo(db).get(player_id)
    return bool(p and p.sim)


def set_tester(db, player_id: uuid.UUID, on: bool, sim: bool = False) -> dict:
    """測試員 tick: on = from now (her next spin is spin 1 again; ticking again restarts), off = normal player.
    sim (owner 12-03): a 模擬玩家 (only with on; off clears it)."""
    p = PlayerRepo(db).update(get(db, player_id), {"tester_since": now_ms() if on else None, "sim": bool(on and sim)})
    return {"id": str(p.id), "tester_since": p.tester_since, "sim": p.sim}


def search(db, q: str | None, status: str | None, limit: int, offset: int) -> dict:   # admin list / search
    rows, total = PlayerRepo(db).search(q, status, limit, offset)
    return {"total": total, "players": [{"id": str(p.id), "display_name": p.display_name,
            "provider": "line" if p.line_user_id else "facebook" if p.facebook_user_id else None,   # None: admin-made player
            "status": p.status, "tester_since": p.tester_since,          # 測試員 column (owner 12-02)
            "sim": p.sim,                                            # 模擬玩家 (owner 12-03)
            "joined_at": p.joined_at, "last_seen_at": p.last_seen_at, "last_active_at": p.last_active_at,
            "starters": _starters(db, p.id),                         # owner 12-02: era_name (X) column
            **_play(db, p.id)} for p in rows]}                       # list row + coins, spins, slot totals, last device


def _starters(db, pid) -> list[dict]:
    from controller import maid_assign                               # local: maid_assign imports player
    return maid_assign.summary(db, pid)


def _play(db, pid) -> dict:
    """What the admin list shows of a player's play: coin / spin balances, slot totals (from the ledger), last device."""
    from controller import pbl                                       # local: pbl imports player
    bal = {x["kind"]: x["balance"] for x in pbl.balances(db, pid)["balances"]}
    t = pbl.slot_totals(db, pid)
    return {"coins": int(bal.get("coin", 0)), "spins_left": int(bal.get("spin", 0)), "slot_spins": t["spins"],
            "slot_coins": int(t["paid"].get("coin", 0)), "slot_last_at": t["last_at"], "device": PlayerRepo(db).last_device(pid)}


def view(db, p: Player) -> dict:                                     # what the player (and the admin) sees
    return {"id": str(p.id), "display_name": p.display_name, "created_at": p.created_at, "status": p.status,
            "joined_at": p.joined_at, "last_active_at": p.last_active_at, "locale": p.locale,
            "notify_push": p.notify_push, "quiet_from_min": p.quiet_from_min, "quiet_to_min": p.quiet_to_min,
            "consents": consents(db, p.id)}                          # old /me fields + old /member fields


# ---------- admin: one player's details (owner 11-29: track everything the player does) ----------

def log(db, player_id: uuid.UUID, kind: str | None, before: int | None, limit: int) -> dict:
    get(db, player_id)                                               # 404 if missing
    r = PlayerRepo(db)
    rows = r.logs(player_id, kind, before, limit)
    return {"rows": [{"id": str(x.id), "kind": x.kind, "at": x.at, "detail": x.detail} for x in rows],
            "kinds": [{"kind": k, "count": n} for k, n in r.kinds(player_id)],
            "next_before": rows[-1].at if len(rows) == min(max(limit, 1), 200) else None}


def pbl_view(db, player_id: uuid.UUID) -> dict:
    """Points, badges and leaderboard places of one player (the PBL part of the player page)."""
    from controller import pbl                                       # local: pbl imports player
    get(db, player_id)
    boards = []
    for lb in pbl.leaderboards(db, active_only=True):
        period = (lb.periods or ["all"])[0]
        try:
            rk = pbl.ranking(db, lb.key, period, None, player_id)
            boards.append({"key": lb.key, "name": lb.name, "point_kind": lb.point_kind, "period": period,
                           "period_key": rk["period_key"], "me": rk["me"], "size": lb.size})
        except AppError:
            continue
    return {"points": pbl.balances(db, player_id)["balances"], "badges": pbl.my_badges(db, player_id), "leaderboards": boards}


def set_status(db, player_id: uuid.UUID, status: str, reason: str, who: str) -> dict:
    """Suspend / restore / mark left, with a reason; logged in the player's own log (who, why, from what)."""
    if status not in ("active", "suspended", "left"):
        raise AppError(400, "player.bad_status", "狀態只能是 active、suspended、left")
    if not (reason or "").strip():
        raise AppError(400, "player.no_reason", "要填原因")
    p = get(db, player_id)
    old = p.status
    PlayerRepo(db).update(p, {"status": status})
    PlayerRepo(db).add_logs([PlayerLog(id=uuid7(), player_id=p.id, kind="admin_status",
                                       detail={"from": old, "to": status, "reason": reason.strip()[:500], "by": who})])
    if status != "active":                                           # 即時推播: close their open games at once (owner 12-02)
        from controller import live
        live.kick(p.id)
    return view(db, p)


def adjust_points(db, player_id: uuid.UUID, kind: str, delta: int, reason: str, who: str) -> dict:
    """Give or take points by hand (support), with a reason; one ledger row + one log row (who, why)."""
    from controller import pbl
    if not (reason or "").strip():
        raise AppError(400, "player.no_reason", "要填原因")
    get(db, player_id)
    r = pbl.award_points(db, player_id, kind, delta, f"admin: {reason.strip()[:150]}", f"admin:{uuid7()}")
    p = get(db, player_id)
    PlayerRepo(db).add_logs([PlayerLog(id=uuid7(), player_id=player_id, kind="admin_points",
                                       detail={"kind": kind, "delta": delta, "reason": reason.strip()[:500], "by": who,
                                               "balance_after": r["balance_after"]})])
    return r
