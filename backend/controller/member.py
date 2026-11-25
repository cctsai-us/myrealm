"""Members: profile and preferences on top of game.player, consent history, login and behavior events
(doc/proposal_events.md). Never stores ID numbers, address, phone, income, health, religion, politics or IP."""
from __future__ import annotations

import json
import re
import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from uuid_utils.compat import uuid7

from helper.errors import AppError
from helper.time import now_ms
from model.member import Member, MemberConsent, PlayerEvent
from model.player import Player

MAX_EVENTS = 50                                                      # per POST /events (proposal_events.md)
MAX_DETAIL = 4096                                                    # bytes of detail JSON (also a DB check)
CLIENT_KEYS = ("os", "lang", "in_client", "line_ver")                # what the page may tell us in X-Client


def ensure(db: Session, player_id: uuid.UUID) -> Member:
    """The player's member row, created on first need (race-free)."""
    db.execute(insert(Member).values(player_id=player_id).on_conflict_do_nothing(index_elements=[Member.player_id]))
    db.flush()
    return db.get(Member, player_id)


def client_info(header: str) -> dict:
    """X-Client header (JSON from liff.getOS / getLanguage ...): only the known keys, short values."""
    try:
        d = json.loads(header) if header else {}
    except ValueError:
        return {}
    if not isinstance(d, dict):
        return {}
    return {k: (v[:40] if isinstance(v, str) else v) for k, v in d.items()
            if k in CLIENT_KEYS and isinstance(v, (str, bool, int))}


def on_login(db: Session, p: Player, line_sub: str, line_name: str | None, client: dict) -> None:
    """A LINE token was verified for the first time: log `login`, refresh last_active_at."""
    m = ensure(db, p.id)
    now = now_ms()
    m.last_active_at = now
    detail = {"line_name": line_name, "sub_tail": line_sub[-4:], **client}
    db.add(PlayerEvent(id=uuid7(), player_id=p.id, kind="login", detail=detail, at=now))
    db.commit()


def record(db: Session, p: Player, events: list[dict]) -> int:
    """Behavior events from the page ([{kind, detail}]); all or nothing."""
    if not events:
        return 0
    if len(events) > MAX_EVENTS:
        raise AppError(400, "events.too_many", f"一次最多 {MAX_EVENTS} 筆")
    rows = []
    for e in events:
        kind, detail = e.get("kind"), e.get("detail") or {}
        if not isinstance(kind, str) or not 1 <= len(kind) <= 64:
            raise AppError(400, "events.bad_kind", "kind 必須是 1 到 64 字")
        if not isinstance(detail, dict):
            raise AppError(400, "events.bad_detail", "detail 必須是物件")
        if len(json.dumps(detail, ensure_ascii=False).encode()) > MAX_DETAIL:
            raise AppError(400, "events.detail_too_big", "detail 超過 4 KB")
        rows.append(PlayerEvent(id=uuid7(), player_id=p.id, kind=kind, detail=detail))
    db.add_all(rows)
    db.commit()
    return len(rows)


def consents(db: Session, player_id: uuid.UUID) -> dict:
    """kind -> latest {version, granted, at}."""
    out: dict = {}
    for c in db.scalars(select(MemberConsent).where(MemberConsent.player_id == player_id).order_by(MemberConsent.at)):
        out[c.kind] = {"version": c.version, "granted": c.granted, "at": c.at}
    return out


def add_consent(db: Session, p: Player, kind: str, version: str, granted: bool) -> dict:
    if not 1 <= len(kind) <= 64 or not 1 <= len(version) <= 64:
        raise AppError(400, "member.bad_consent", "kind 與 version 必須是 1 到 64 字")
    ensure(db, p.id)
    db.add(MemberConsent(id=uuid7(), player_id=p.id, kind=kind, version=version, granted=granted, at=now_ms()))
    db.commit()
    return consents(db, p.id)


def update(db: Session, player_id: uuid.UUID, changes: dict) -> Member:
    """Only the given fields; values are checked by the DB constraints too."""
    m = ensure(db, player_id)
    for k in ("quiet_from_min", "quiet_to_min"):
        v = changes.get(k)
        if v is not None and not 0 <= v <= 1439:
            raise AppError(400, "member.bad_quiet", "勿擾時段必須是 0 到 1439 分")
    if "locale" in changes:
        if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", changes["locale"] or ""):
            raise AppError(400, "member.bad_locale", "語言代碼格式錯誤")
    if "status" in changes and changes["status"] not in ("active", "suspended", "left"):
        raise AppError(400, "member.bad_status", "狀態只能是 active、suspended、left")
    for k, v in changes.items():
        setattr(m, k, v)
    db.commit()
    db.refresh(m)
    return m


def view(db: Session, m: Member) -> dict:
    return {"player_id": str(m.player_id), "status": m.status, "joined_at": m.joined_at,
            "last_active_at": m.last_active_at, "locale": m.locale, "notify_push": m.notify_push,
            "quiet_from_min": m.quiet_from_min, "quiet_to_min": m.quiet_to_min,
            "consents": consents(db, m.player_id)}
