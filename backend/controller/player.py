"""Players: created on first sign-in, profile and preferences, consent history, login and behavior events
(doc/proposal_events.md). All DB access through model.player.PlayerRepo. Never stores ID numbers, address, phone,
income, health, religion, politics or IP."""
from __future__ import annotations                                   # type hints as text

import json                                                          # X-Client header, detail size
import re                                                            # locale format
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # unix ms
from model.player import Player, PlayerConsent, PlayerEvent, PlayerRepo   # Repo only; no sqlalchemy here

MAX_EVENTS = 50                                                      # per POST /player/events
MAX_DETAIL = 4096                                                    # bytes of detail JSON (also a DB check)
CLIENT_KEYS = ("os", "lang", "in_client", "line_ver")                # what the page may tell us in X-Client
STATUSES = ("active", "suspended", "left")                           # also a DB check


def sign_in(db, line_user_id: str, name: str | None) -> Player:     # LINE token verified -> player
    return PlayerRepo(db).upsert_sign_in(line_user_id, name, now_ms())   # race-free upsert


def get(db, player_id: uuid.UUID) -> Player:                         # one player or 404
    p = PlayerRepo(db).get(player_id)                                # the row
    if p is None:                                                    # no such player
        raise AppError(404, "player.not_found", "沒有這位玩家")       # same code as before
    return p                                                         # found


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
        rows.append(PlayerEvent(id=uuid7(), player_id=p.id, kind=kind, detail=detail))   # ready to store
    PlayerRepo(db).add_events(rows)                                  # one commit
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


def view(db, p: Player) -> dict:                                     # what the player (and the admin) sees
    return {"id": str(p.id), "display_name": p.display_name, "created_at": p.created_at, "status": p.status,
            "joined_at": p.joined_at, "last_active_at": p.last_active_at, "locale": p.locale,
            "notify_push": p.notify_push, "quiet_from_min": p.quiet_from_min, "quiet_to_min": p.quiet_to_min,
            "consents": consents(db, p.id)}                          # old /me fields + old /member fields
