# member 併入 player、刪除 /me（完整程式碼，待核准）

結構已核准（2026-11-24）。對外網址：

| 現在 | 改成 |
|---|---|
| GET /api/v1/me | GET /api/v1/player |
| GET /api/v1/member、PATCH /api/v1/member | GET /api/v1/player（同一個，內容合併）、PATCH /api/v1/player |
| POST /api/v1/member/consents | POST /api/v1/player/consents |
| POST /api/v1/events | POST /api/v1/player/events |
| GET /api/v1/me/points、/me/badges | GET /api/v1/player/points、/player/badges |
| GET、PATCH /api/v1/admin/members/{id} | GET、PATCH /api/v1/admin/players/{id} |

## 1. `backend/migrations/versions/0012_member_to_player.py`（新增）

```python
"""member merged into player (owner 2026-11-24 "CHANGE TO PLAYER"): game.member's columns move onto game.player
(rows copied), game.member is dropped, game.member_consent becomes game.player_consent. game.player_event stays.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-24
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0011

revision: str = "0012"                                               # this migration
down_revision: Union[str, None] = "0011"                             # after the Facebook id
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE game.player
          ADD COLUMN status text NOT NULL DEFAULT 'active',          -- active, suspended, left
          ADD COLUMN joined_at bigint NOT NULL DEFAULT sys.now_ms(), -- unix ms
          ADD COLUMN last_active_at bigint,                          -- unix ms of the last login
          ADD COLUMN locale text NOT NULL DEFAULT 'zh-TW',           -- BCP 47 tag
          ADD COLUMN notify_push boolean NOT NULL DEFAULT true,      -- maid may push messages
          ADD COLUMN quiet_from_min smallint,                        -- quiet hours start, minute of the day
          ADD COLUMN quiet_to_min smallint,                          -- quiet hours end, minute of the day
          ADD CONSTRAINT ck_player_status CHECK (status IN ('active', 'suspended', 'left')),
          ADD CONSTRAINT ck_player_locale CHECK (locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'),
          ADD CONSTRAINT ck_player_quiet_from_min CHECK (quiet_from_min BETWEEN 0 AND 1439),
          ADD CONSTRAINT ck_player_quiet_to_min CHECK (quiet_to_min BETWEEN 0 AND 1439)
        """
    )
    op.execute(
        """
        UPDATE game.player p SET status = m.status, joined_at = m.joined_at, last_active_at = m.last_active_at,
               locale = m.locale, notify_push = m.notify_push, quiet_from_min = m.quiet_from_min,
               quiet_to_min = m.quiet_to_min
          FROM game.member m WHERE m.player_id = p.id                -- every member row onto its player
        """
    )
    op.execute("DROP TABLE game.member")                             # its data now lives on game.player
    op.execute("ALTER TABLE game.member_consent RENAME TO player_consent")                           # same rows
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT pk_member_consent TO pk_player_consent")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT fk_member_consent_player_id_player "
               "TO fk_player_consent_player_id_player")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT ck_member_consent_kind TO ck_player_consent_kind")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT ck_member_consent_version "
               "TO ck_player_consent_version")
    op.execute("ALTER INDEX game.ix_member_consent_player_id_kind_at RENAME TO ix_player_consent_player_id_kind_at")


def downgrade() -> None:
    op.execute("ALTER INDEX game.ix_player_consent_player_id_kind_at RENAME TO ix_member_consent_player_id_kind_at")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT ck_player_consent_version "
               "TO ck_member_consent_version")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT ck_player_consent_kind TO ck_member_consent_kind")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT fk_player_consent_player_id_player "
               "TO fk_member_consent_player_id_player")
    op.execute("ALTER TABLE game.player_consent RENAME CONSTRAINT pk_player_consent TO pk_member_consent")
    op.execute("ALTER TABLE game.player_consent RENAME TO member_consent")
    op.execute(
        """
        CREATE TABLE game.member (                                   -- 0003's table, refilled from player
          player_id uuid NOT NULL,
          status text NOT NULL DEFAULT 'active',
          joined_at bigint NOT NULL DEFAULT sys.now_ms(),
          last_active_at bigint,
          locale text NOT NULL DEFAULT 'zh-TW',
          notify_push boolean NOT NULL DEFAULT true,
          quiet_from_min smallint,
          quiet_to_min smallint,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_member PRIMARY KEY (player_id),
          CONSTRAINT fk_member_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_member_status CHECK (status IN ('active', 'suspended', 'left')),
          CONSTRAINT ck_member_locale CHECK (locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'),
          CONSTRAINT ck_member_quiet_from_min CHECK (quiet_from_min BETWEEN 0 AND 1439),
          CONSTRAINT ck_member_quiet_to_min CHECK (quiet_to_min BETWEEN 0 AND 1439)
        )
        """
    )
    op.execute("INSERT INTO game.member (player_id, status, joined_at, last_active_at, locale, notify_push, "
               "quiet_from_min, quiet_to_min) SELECT id, status, joined_at, last_active_at, locale, notify_push, "
               "quiet_from_min, quiet_to_min FROM game.player")      # one member row per player
    op.execute("ALTER TABLE game.player DROP CONSTRAINT ck_player_quiet_to_min, DROP CONSTRAINT ck_player_quiet_from_min, "
               "DROP CONSTRAINT ck_player_locale, DROP CONSTRAINT ck_player_status, DROP COLUMN quiet_to_min, "
               "DROP COLUMN quiet_from_min, DROP COLUMN notify_push, DROP COLUMN locale, DROP COLUMN last_active_at, "
               "DROP COLUMN joined_at, DROP COLUMN status")          # back to 0011's player
```

## 2. `backend/model/player.py`（完整）

```python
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
    __table_args__ = (Index("ix_player_consent_player_id_kind_at", "player_id", "kind", "at"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # terms, privacy, push ...
    version: Mapped[str] = mapped_column(Text, nullable=False)       # version of the text agreed to
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)   # false = withdrawn
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


class PlayerEvent(IdMixin, Base):
    __tablename__ = "player_event"                                   # login and behavior log
    __table_args__ = (Index("ix_player_event_player_id_at", "player_id", "at"),
                      Index("ix_player_event_kind_at", "kind", "at"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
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
        stmt = insert(Player).values(id=uuid7(), line_user_id=line_user_id, display_name=name, last_seen_at=now)
        stmt = stmt.on_conflict_do_update(                           # already there: refresh name + last_seen
            index_elements=[Player.line_user_id],
            set_={"last_seen_at": now, "updated_at": now, **({"display_name": name} if name else {})})
        pid = self.db.execute(stmt.returning(Player.id)).scalar_one()   # race-free
        self.db.commit()                                             # one sign-in per call
        p = self.db.get(Player, pid)
        self.db.refresh(p)                                           # DB values (created_at)
        return p

    def update(self, p: Player, changes: dict) -> Player:
        for k, v in changes.items():
            setattr(p, k, v)                                         # only the given fields
        self.db.commit()                                             # DB checks run here too
        self.db.refresh(p)                                           # what the DB holds
        return p

    def log_login(self, p: Player, detail: dict, now: int) -> None:
        p.last_active_at = now                                       # last login
        self.db.add(PlayerEvent(id=uuid7(), player_id=p.id, kind="login", detail=detail, at=now))   # the event
        self.db.commit()

    def add_events(self, rows: list[PlayerEvent]) -> None:
        self.db.add_all(rows)                                        # all or nothing
        self.db.commit()

    def consents(self, player_id: uuid.UUID) -> list[PlayerConsent]:
        return list(self.db.scalars(select(PlayerConsent).where(PlayerConsent.player_id == player_id)
                                    .order_by(PlayerConsent.at)))   # oldest first: the last one wins

    def add_consent(self, c: PlayerConsent) -> None:
        self.db.add(c)                                               # append-only
        self.db.commit()
```

## 3. `backend/controller/player.py`（完整；原 controller/member.py 的邏輯搬進來）

```python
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


def sign_in(db, line_user_id: str, name: str | None) -> Player:
    """Create or refresh the player (race-free upsert in the Repo)."""
    return PlayerRepo(db).upsert_sign_in(line_user_id, name, now_ms())


def get(db, player_id: uuid.UUID) -> Player:
    p = PlayerRepo(db).get(player_id)                                # the row
    if p is None:                                                    # no such player
        raise AppError(404, "player.not_found", "沒有這位玩家")
    return p


def client_info(header: str) -> dict:
    """X-Client header (JSON from liff.getOS / getLanguage ...): only the known keys, short values."""
    try:
        d = json.loads(header) if header else {}                     # optional
    except ValueError:                                               # not JSON: ignore
        return {}
    if not isinstance(d, dict):                                      # not an object: ignore
        return {}
    return {k: (v[:40] if isinstance(v, str) else v) for k, v in d.items()
            if k in CLIENT_KEYS and isinstance(v, (str, bool, int))}   # known keys, short values


def on_login(db, p: Player, line_sub: str, line_name: str | None, client: dict) -> None:
    """A LINE token was verified for the first time: log `login`, refresh last_active_at."""
    detail = {"line_name": line_name, "sub_tail": line_sub[-4:], **client}   # never the whole id
    PlayerRepo(db).log_login(p, detail, now_ms())


def record(db, p: Player, events: list[dict]) -> int:
    """Behavior events from the page ([{kind, detail}]); all or nothing."""
    if not events:                                                   # nothing sent
        return 0
    if len(events) > MAX_EVENTS:                                     # one batch at a time
        raise AppError(400, "events.too_many", f"一次最多 {MAX_EVENTS} 筆")
    rows = []                                                        # checked rows
    for e in events:
        kind, detail = e.get("kind"), e.get("detail") or {}         # one event
        if not isinstance(kind, str) or not 1 <= len(kind) <= 64:    # short name
            raise AppError(400, "events.bad_kind", "kind 必須是 1 到 64 字")
        if not isinstance(detail, dict):                             # an object
            raise AppError(400, "events.bad_detail", "detail 必須是物件")
        if len(json.dumps(detail, ensure_ascii=False).encode()) > MAX_DETAIL:   # small
            raise AppError(400, "events.detail_too_big", "detail 超過 4 KB")
        rows.append(PlayerEvent(id=uuid7(), player_id=p.id, kind=kind, detail=detail))
    PlayerRepo(db).add_events(rows)                                  # one commit
    return len(rows)


def consents(db, player_id: uuid.UUID) -> dict:
    """kind -> latest {version, granted, at}."""
    return {c.kind: {"version": c.version, "granted": c.granted, "at": c.at}
            for c in PlayerRepo(db).consents(player_id)}             # oldest first, so the last one wins


def add_consent(db, p: Player, kind: str, version: str, granted: bool) -> dict:
    if not 1 <= len(kind) <= 64 or not 1 <= len(version) <= 64:      # same limits as the DB
        raise AppError(400, "player.bad_consent", "kind 與 version 必須是 1 到 64 字")
    PlayerRepo(db).add_consent(PlayerConsent(id=uuid7(), player_id=p.id, kind=kind, version=version,
                                             granted=granted, at=now_ms()))   # append
    return consents(db, p.id)                                        # the new state


def update(db, p: Player, changes: dict) -> Player:
    """Only the given fields; values are checked by the DB constraints too."""
    for k in ("quiet_from_min", "quiet_to_min"):
        v = changes.get(k)
        if v is not None and not 0 <= v <= 1439:                     # minute of the day
            raise AppError(400, "player.bad_quiet", "勿擾時段必須是 0 到 1439 分")
    if "locale" in changes and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", changes["locale"] or ""):
        raise AppError(400, "player.bad_locale", "語言代碼格式錯誤")
    if "status" in changes and changes["status"] not in STATUSES:
        raise AppError(400, "player.bad_status", "狀態只能是 active、suspended、left")
    return PlayerRepo(db).update(p, changes)


def view(db, p: Player) -> dict:
    """What the player (and the admin) sees."""
    return {"id": str(p.id), "display_name": p.display_name, "created_at": p.created_at, "status": p.status,
            "joined_at": p.joined_at, "last_active_at": p.last_active_at, "locale": p.locale,
            "notify_push": p.notify_push, "quiet_from_min": p.quiet_from_min, "quiet_to_min": p.quiet_to_min,
            "consents": consents(db, p.id)}
```
（`view` 多了 db 參數，回傳原本 /me 的三個欄位＋原本 /member 的欄位；原本 /member 的 `player_id` 欄位改叫 `id`。）

## 4. `backend/router/player.py`（完整；原 router/member.py 的路由搬進來）

```python
"""The signed-in player: profile and preferences, consents, behavior events; admin: one player, status."""
import uuid                                                          # path ids
from typing import Any                                               # event detail

from fastapi import APIRouter, Depends                               # routes
from pydantic import BaseModel, Field                                # bodies
from sqlalchemy.orm import Session                                   # type of the injected session

from controller import player                                        # everything goes through the controller
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Access
from dependency.line import current_player                           # LINE token -> player
from helper.errors import AppError                                   # 400 on nulls
from model.player import Player                                      # type

router = APIRouter(prefix="/player", tags=["player"])                # /api/v1/player...
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


class PlayerIn(BaseModel):
    locale: str | None = None                                        # BCP 47
    notify_push: bool | None = None                                  # maid may push
    quiet_from_min: int | None = None                                # minute of the day
    quiet_to_min: int | None = None


class ConsentIn(BaseModel):
    kind: str                                                        # terms, privacy ...
    version: str                                                     # version agreed to
    granted: bool                                                    # false = withdrawn


class EventIn(BaseModel):
    kind: str                                                        # page_view ...
    detail: dict[str, Any] = Field(default_factory=dict)             # small facts


class EventsIn(BaseModel):
    events: list[EventIn]                                            # one batch


class AdminPlayerIn(BaseModel):
    status: str                                                      # active / suspended / left


@router.get("")                                                      # who am I (signs in on first call)
def me(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return player.view(db, p)


@router.patch("")                                                    # my preferences
def update_me(body: PlayerIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    changes = body.model_dump(exclude_unset=True)                    # only what was sent
    if changes.get("locale", "") is None or changes.get("notify_push", False) is None:
        raise AppError(400, "player.null", "locale、notify_push 不可為空")
    return player.view(db, player.update(db, p, changes))


@router.post("/consents")                                            # agree / withdraw
def consent(body: ConsentIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"consents": player.add_consent(db, p, body.kind, body.version, body.granted)}


@router.post("/events")                                              # behavior log from the page
def events(body: EventsIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"stored": player.record(db, p, [e.model_dump() for e in body.events])}


@admin_router.get("/players/{player_id}")                            # one player
def get_player(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.get(db, player_id))


@admin_router.patch("/players/{player_id}")                          # suspend / reactivate
def set_status(player_id: uuid.UUID, body: AdminPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.update(db, player.get(db, player_id), {"status": body.status}))
```

## 5. 其他改動

| 檔案 | 改動 |
|---|---|
| `backend/model/member.py`、`controller/member.py`、`router/member.py` | 刪除 |
| `backend/main.py` | `from router import asset, maid, mansion, member, pbl` → 拿掉 member；`for mod in (maid, mansion, member, pbl, asset)` → 拿掉 member；`player_router` 加上 `admin_router` 也掛上 |
| `backend/dependency/line.py` | `from controller import line_auth, member, player` → `line_auth, player`；`member.on_login(db, p, sub, name, member.client_info(x_client))` → `player.on_login(db, p, sub, name, player.client_info(x_client))` |
| `backend/router/pbl.py` | `@router.get("/me/points")` → `"/player/points"`；`"/me/badges"` → `"/player/badges"` |
| `backend/controller/pbl.py` RANK_SQL | `FROM game.point_txn t LEFT JOIN game.member m ON m.player_id = t.player_id` → `FROM game.point_txn t JOIN game.player m ON m.id = t.player_id`；`coalesce(m.status, 'active') = 'active'` → `m.status = 'active'` |
| `web/apps/maid/src/app/[locale]/page.tsx` 第 8 行 | `api('/api/v1/me')` → `api('/api/v1/player')` |
| `backend/tests/test_member.py` → `tests/test_player.py` | 網址照上表換；`member.*` 呼叫換 `player.*`；回傳的 `player_id` 欄位改 `id` |
| `backend/tests/test_me.py`、`test_pbl.py`、`test_secrets.py`、`test_chat.py`、其他用到 `/me` 的測試 | 網址照上表換 |

## 驗證
1. 拋棄式資料庫：upgrade → 全部 tests → downgrade → upgrade（資料來回不掉）。
2. grep 確認沒有 `/me`、`member` 殘留（文件除外）。
3. dev 跑 0012；讀回 `game.player` 那 1 位的 status/locale 與原 member 一致；`player_consent` 存在、`member` 不在。
4. 實際網址：`/api/v1/player` 沒 token 回 401；`/api/v1/me`、`/api/v1/member` 回 404；MINI App 首頁開場照常播放。
