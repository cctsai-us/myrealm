> 作廢（2026-11-26）：已由 `doc/proposal_admin_v001_1_eras.md` 取代。

# 提案：後台 v0.01 第 2 步 —— 模組 1「地點與史實＋主要人物」完整程式

依 `doc/proposal_admin_v001.md`（老闆 2026-11-26 OK）的順序，先做第 1 個模組。這是提案，還沒寫進任何檔案。
其他模組（斷紋、女僕、經濟…）等這個做完，再一個一個提。

## 和第 1 步結構不一樣的地方（請老闆一起確認）

1. **migration 編號**：先做這個模組，所以它是 `0013_history.py`；斷紋改為 0014，女僕 0015，經濟 0016，NPC 0017。
2. **素材要多兩種**：場景圖 `scene`、主要人物全身圖 `figure`，所以要改 `controller/asset.py` 和 `router/asset.py`。
   第 1 步的檔案結構沒有列這兩個檔。
3. **後台上傳圖片**：新增 `POST /admin/assets/upload`。用 JSON 傳 base64，不用加新套件；只收 PNG、JPEG，最大 15 MB。
   檔案存在 `ASSET_ROOT/history/<sha256>.<副檔名>`。老闆自己上傳的圖直接算核准，審核備註寫「管理員上傳」。
4. **新增元件 `AssetPicker.tsx`**：上傳或貼素材編號、顯示目前的圖。第 1 步的結構沒有列這個檔。
5. **「出場的史實」不另開表**：由「史實頁面上放了哪些人物」推出來。人物在這個史實裡的角色寫在頁面上。

## 規格裡不清楚、我先照 json 放的地方（老闆決定）

- **三層名稱**（CC 2026-11-26 決定）：era（時代）→ site（地點）→ event（史實）。本能寺之變是 era，愛宕山是 site，愛宕山連歌會是愛宕山底下的 event。地點資料已在 `backend/data/eras/`（見那裡的 README.md）。
- **偏好屬性的時間表**：規格寫「每個屬性等級對應的時間可設定」。我做成一串
  `{"attr_min": 屬性至少幾點, "time_pct": 修復時間的百分比}`，例如 `[{"attr_min":0,"time_pct":100},{"attr_min":50,"time_pct":80}]`。
- **範本裡沒有資料的欄位一律留空**，不編內容：信、頁面文字、出處、修復等級、任務經費。
  史實的出處沒填、沒勾「已查證」就不能上線，所以範本匯入後一定是未上線。

## 上線規則（controller 檢查）

- **史實**：出處至少 1 筆、勾「已查證」、至少 1 個修復等級。頁面要從 1 號連號：
  第 1 頁是「時間地點」，最後 1 頁是「斷紋」，中間至少 1 頁「歷史」，每頁都有已核准的場景圖。
- **地點**：名稱、日期、信都有填，場景圖已核准，底下至少 1 個已上線的史實。
- **停用**：地點已上線時，不能停用它最後一個已上線的史實，要先停用地點。

## 檔案

| 檔案 | 新增／修改 | 內容 |
|---|---|---|
| `backend/migrations/versions/0013_history.py` | 新增 | 8 張表＋素材加兩種 |
| `backend/model/history.py` | 新增 | 資料表類別＋HistoryRepo（所有讀寫） |
| `backend/controller/history.py` | 新增 | 新增／修改／刪除、上線檢查、範本匯入 |
| `backend/router/history.py` | 新增 | 管理 API |
| `backend/controller/asset.py` | 修改 | scene、figure 兩種素材；上傳 |
| `backend/router/asset.py` | 修改 | 上傳 API；搜尋可依種類篩選 |
| `backend/model/asset.py` | 修改 | 搜尋加 kind 篩選 |
| `backend/main.py` | 修改 | 掛上 history 模組 |
| `backend/data/eras/` | 已有 | 27 個時代、本能寺之變 10 個地點（`eras/honnoji_1582/sites/*/site.json`） |
| `backend/tests/test_history.py` | 新增 | 測試 |
| `web/apps/admin/src/app/[locale]/layout.tsx` | 修改 | 選單加「地點與史實」「主要人物」 |
| `web/apps/admin/src/app/[locale]/sites/page.tsx` | 新增 | 時代、地點列表、匯入範本 |
| `web/apps/admin/src/app/[locale]/sites/[id]/page.tsx` | 新增 | 地點編輯＋史實編輯＋手機預覽 |
| `web/apps/admin/src/app/[locale]/figures/page.tsx` | 新增 | 主要人物 |
| `web/apps/admin/src/components/AssetPicker.tsx` | 新增 | 上傳／選圖 |
| `web/apps/admin/src/components/CropBox.tsx` | 新增 | 拖曳裁切框 |
| `web/apps/admin/src/components/PhonePreview.tsx` | 新增 | 手機滑動預覽 |
| `web/apps/admin/src/i18n/locales/*.json` | 修改 | 4 種語言加選單和欄位名稱 |

---

## 1. `backend/migrations/versions/0013_history.py`（新增）

```python
"""Sites and 史實 (event) for the admin site (spec myrealm_admin_v0.01 2-1, 2-2) and the real historical people
who appear in them (1-3). Eras are for planning only. Scene and figure images are game.asset rows of two new kinds.

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-26
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0012

revision: str = "0013"                                               # this migration
down_revision: Union[str, None] = "0012"                             # after member -> player
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

CODE = "^[a-z][a-z0-9_]{0,63}$"                                      # SITE_ID / EVENT_ID / figure code shape


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE game.era (
          id uuid NOT NULL,                                          -- uuid7 from the app
          code text NOT NULL,                                        -- e.g. azuchi_momoyama
          name text NOT NULL,                                        -- e.g. 安土桃山時代
          sort integer NOT NULL DEFAULT 0,                           -- list order in the admin site
          note text,                                                 -- free admin note
          created_at bigint NOT NULL DEFAULT sys.now_ms(),           -- unix ms
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),           -- unix ms
          CONSTRAINT pk_era PRIMARY KEY (id),
          CONSTRAINT uq_era_code UNIQUE (code),
          CONSTRAINT ck_era_code CHECK (code ~ '{CODE}')
        )""")
    op.execute(f"""
        CREATE TABLE game.site (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- SITE_ID
          name text NOT NULL,                                        -- e.g. 京都・本能寺之變
          date_text text NOT NULL DEFAULT '',                        -- e.g. 5/27–28（舊曆）, shown as written
          era_id uuid,                                               -- planning only; never shown to players
          scene_asset_id uuid,                                       -- 地點場景插圖 (asset kind scene)
          scene_crop jsonb,                                          -- {{x,y,w,h}} in source pixels, NULL = whole image
          letter text NOT NULL DEFAULT '',                           -- the former master's letter
          reward_maid_id uuid,                                       -- ★5 maid given when every event is repaired
          reward_clue text NOT NULL DEFAULT '',                      -- the clue given with it
          live boolean NOT NULL DEFAULT false,                       -- false: never drawn as a player's next site
          sort integer NOT NULL DEFAULT 0,                           -- admin list order only (play order is random)
          note text,                                                 -- free admin note
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_site PRIMARY KEY (id),
          CONSTRAINT uq_site_code UNIQUE (code),
          CONSTRAINT ck_site_code CHECK (code ~ '{CODE}'),
          CONSTRAINT fk_site_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE SET NULL,
          CONSTRAINT fk_site_scene_asset_id_asset FOREIGN KEY (scene_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL,
          CONSTRAINT fk_site_reward_maid_id_maid FOREIGN KEY (reward_maid_id) REFERENCES game.maid (id) ON DELETE SET NULL
        )""")
    op.execute(f"""
        CREATE TABLE game.event (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- EVENT_ID
          site_id uuid NOT NULL,                                 -- the site it belongs to
          sort integer NOT NULL DEFAULT 0,                           -- order inside the site
          title text NOT NULL,                                       -- e.g. 愛宕山連歌會
          mission_cost integer NOT NULL DEFAULT 0,                   -- 任務經費 coins; not refunded on a loss
          sources jsonb NOT NULL DEFAULT '[]'::jsonb,                -- [{{title, url}}] checked sources
          verified boolean NOT NULL DEFAULT false,                   -- 史實查證 box
          preferred_attr text,                                       -- str / int / end; admin only, never shown
          attr_time jsonb NOT NULL DEFAULT '[]'::jsonb,              -- [{{attr_min, time_pct}}] repair time by attribute
          live boolean NOT NULL DEFAULT false,                       -- false: not playable
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_event PRIMARY KEY (id),
          CONSTRAINT uq_event_code UNIQUE (code),
          CONSTRAINT ck_event_code CHECK (code ~ '{CODE}'),
          CONSTRAINT ck_event_mission_cost CHECK (mission_cost >= 0),
          CONSTRAINT ck_event_preferred_attr CHECK (preferred_attr IN ('str', 'int', 'end')),
          CONSTRAINT fk_event_site_id_site FOREIGN KEY (site_id) REFERENCES game.site (id) ON DELETE CASCADE
        )""")
    op.execute("CREATE INDEX ix_event_site_id ON game.event (site_id)")   # a site's event
    op.execute(f"""
        CREATE TABLE game.figure (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- e.g. akechi_mitsuhide
          name text NOT NULL,                                        -- 明智光秀
          kana text NOT NULL DEFAULT '',                             -- あけち みつひで
          title text NOT NULL DEFAULT '',                            -- 身分 in general (the role per event is on the page)
          historical jsonb NOT NULL DEFAULT '{{}}'::jsonb,           -- checked facts and sources
          design jsonb NOT NULL DEFAULT '{{}}'::jsonb,               -- age look, height, figure, outfit, detail, prompt
          reference_images jsonb NOT NULL DEFAULT '[]'::jsonb,       -- [{{desc, url}}]
          full_asset_id uuid,                                        -- full-body image (asset kind figure)
          bust_crop jsonb,                                           -- {{x,y,w,h}}: the chest-up crop shown in the app
          note text,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_figure PRIMARY KEY (id),
          CONSTRAINT uq_figure_code UNIQUE (code),
          CONSTRAINT ck_figure_code CHECK (code ~ '{CODE}'),
          CONSTRAINT fk_figure_full_asset_id_asset FOREIGN KEY (full_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("""
        CREATE TABLE game.event_page (
          id uuid NOT NULL,
          event_id uuid NOT NULL,
          page_no integer NOT NULL,                                  -- 1, 2, ... swipe order
          kind text NOT NULL,                                        -- time_place / history / rift
          scene_asset_id uuid,                                       -- the page's scene image (asset kind scene)
          scene_crop jsonb,                                          -- {x,y,w,h}, NULL = whole image
          time_text text NOT NULL DEFAULT '',                        -- page 1: 時間
          place_text text NOT NULL DEFAULT '',                       -- page 1: 地點
          body text NOT NULL DEFAULT '',                             -- history: 歷史文字; rift: 被竄改後的文字
          CONSTRAINT pk_event_page PRIMARY KEY (id),
          CONSTRAINT uq_event_page_event_id_page_no UNIQUE (event_id, page_no),
          CONSTRAINT ck_event_page_page_no CHECK (page_no >= 1),
          CONSTRAINT ck_event_page_kind CHECK (kind IN ('time_place', 'history', 'rift')),
          CONSTRAINT fk_event_page_event_id_event FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE CASCADE,
          CONSTRAINT fk_event_page_scene_asset_id_asset FOREIGN KEY (scene_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("""
        CREATE TABLE game.event_page_figure (
          page_id uuid NOT NULL,
          figure_id uuid NOT NULL,
          sort integer NOT NULL DEFAULT 0,                           -- left to right
          role text NOT NULL DEFAULT '',                             -- what this person does in this event
          CONSTRAINT pk_event_page_figure PRIMARY KEY (page_id, figure_id),
          CONSTRAINT fk_event_page_figure_page_id_event_page FOREIGN KEY (page_id) REFERENCES game.event_page (id) ON DELETE CASCADE,
          CONSTRAINT fk_event_page_figure_figure_id_figure FOREIGN KEY (figure_id) REFERENCES game.figure (id) ON DELETE RESTRICT
        )""")                                                        # RESTRICT: a figure on a page cannot be deleted
    op.execute("CREATE INDEX ix_event_page_figure_figure_id ON game.event_page_figure (figure_id)")   # where a figure appears
    op.execute("""
        CREATE TABLE game.event_repair_level (
          event_id uuid NOT NULL,
          level integer NOT NULL,                                    -- 1, 2, ...; the highest = 完成
          cost integer NOT NULL,                                     -- coins for this level
          minutes integer NOT NULL,                                  -- repair time before the attribute bonus
          CONSTRAINT pk_event_repair_level PRIMARY KEY (event_id, level),
          CONSTRAINT ck_event_repair_level_level CHECK (level >= 1),
          CONSTRAINT ck_event_repair_level_cost CHECK (cost >= 0),
          CONSTRAINT ck_event_repair_level_minutes CHECK (minutes >= 0),
          CONSTRAINT fk_event_repair_level_event_id_event FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE CASCADE
        )""")
    op.execute("""
        CREATE TABLE game.event_victim (
          id uuid NOT NULL,
          event_id uuid NOT NULL,
          sort integer NOT NULL DEFAULT 0,                           -- list order
          name text NOT NULL,                                        -- who is harmed when history is rewritten
          note text NOT NULL DEFAULT '',                             -- how
          CONSTRAINT pk_event_victim PRIMARY KEY (id),
          CONSTRAINT fk_event_victim_event_id_event FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE CASCADE
        )""")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # two new kinds
    op.execute("""ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN
                  ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure'))""")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # scene / figure have no owner column
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL)
          OR (kind IN ('scene', 'figure') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL))
        """)                                                         # history tables point at the asset instead


def downgrade() -> None:
    op.execute("DELETE FROM game.asset WHERE kind IN ('scene', 'figure') AND status <> 'approved'")   # guard keeps approved
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # back to 0009's
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL))
        """)                                                         # fails while approved scene/figure rows exist: on purpose
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")
    op.execute("""ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN
                  ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room'))""")
    for t in ("event_victim", "event_repair_level", "event_page_figure", "event_page", "figure", "event",
              "site", "era"):                                    # children first
        op.execute(f"DROP TABLE game.{t}")                           # one table at a time
```

## 2. `backend/model/history.py`（新增）

```python
"""Eras, sites, event (pages, figures on pages, repair levels, victims) and figures, and HistoryRepo: every DB
read and write of them (migration 0013)."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB columns, nullable columns

from sqlalchemy import Boolean, ForeignKey, Integer, Text, delete, func, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.exc import IntegrityError                            # unique / FK clashes
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here
J = lambda d: sql_text(f"'{d}'::jsonb")                              # noqa: E731 - JSONB server default


class Era(IdMixin, AuditMixin, Base):
    __tablename__ = "era"                                            # planning only
    __table_args__ = {"schema": SCHEMA}                              # game.era
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # e.g. azuchi_momoyama
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 安土桃山時代
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # list order
    note: Mapped[Optional[str]] = mapped_column(Text)                # admin note


class Site(IdMixin, AuditMixin, Base):
    __tablename__ = "site"                                       # one historical event
    __table_args__ = {"schema": SCHEMA}                              # game.site
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # SITE_ID
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 京都・本能寺之變
    date_text: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # shown as written
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="SET NULL"))   # planning
    scene_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # 場景插圖
    scene_crop: Mapped[Optional[Any]] = mapped_column(JSONB)         # {x,y,w,h}
    letter: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # 信
    reward_maid_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="SET NULL"))   # ★5
    reward_clue: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # 線索
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # drawable
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # admin list order
    note: Mapped[Optional[str]] = mapped_column(Text)                # admin note


class Event(IdMixin, AuditMixin, Base):
    __tablename__ = "event"                                         # one 史實 inside a site
    __table_args__ = {"schema": SCHEMA}                              # game.event
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # EVENT_ID
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.site.id", ondelete="CASCADE"), nullable=False)   # parent
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # order in the site
    title: Mapped[str] = mapped_column(Text, nullable=False)         # 愛宕山連歌會
    mission_cost: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # 任務經費
    sources: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{title,url}]
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # 已查證
    preferred_attr: Mapped[Optional[str]] = mapped_column(Text)      # str / int / end
    attr_time: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{attr_min,time_pct}]
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # playable


class Figure(IdMixin, AuditMixin, Base):
    __tablename__ = "figure"                                         # a real historical person
    __table_args__ = {"schema": SCHEMA}                              # game.figure
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # akechi_mitsuhide
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 明智光秀
    kana: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # reading
    title: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # 身分
    historical: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # facts + sources
    design: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # look + prompt
    reference_images: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{desc,url}]
    full_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body
    bust_crop: Mapped[Optional[Any]] = mapped_column(JSONB)          # {x,y,w,h} chest-up
    note: Mapped[Optional[str]] = mapped_column(Text)                # admin note


class EventPage(IdMixin, Base):
    __tablename__ = "event_page"                                    # one swipe page
    __table_args__ = {"schema": SCHEMA}                              # game.event_page
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="CASCADE"), nullable=False)   # parent
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)    # 1..n
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # time_place / history / rift
    scene_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # scene
    scene_crop: Mapped[Optional[Any]] = mapped_column(JSONB)         # {x,y,w,h}
    time_text: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # page 1
    place_text: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # page 1
    body: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # history / altered text


class EventPageFigure(Base):
    __tablename__ = "event_page_figure"                             # who is on a page
    __table_args__ = {"schema": SCHEMA}                              # game.event_page_figure
    page_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event_page.id", ondelete="CASCADE"), primary_key=True)   # page
    figure_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.figure.id", ondelete="RESTRICT"), primary_key=True)   # person
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # left to right
    role: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # role in this event


class RepairLevel(Base):
    __tablename__ = "event_repair_level"                            # cost and time per level
    __table_args__ = {"schema": SCHEMA}                              # game.event_repair_level
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="CASCADE"), primary_key=True)   # parent
    level: Mapped[int] = mapped_column(Integer, primary_key=True)    # 1..n
    cost: Mapped[int] = mapped_column(Integer, nullable=False)       # coins
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)    # base time


class Victim(IdMixin, Base):
    __tablename__ = "event_victim"                                  # harmed when history is rewritten
    __table_args__ = {"schema": SCHEMA}                              # game.event_victim
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="CASCADE"), nullable=False)   # parent
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")   # list order
    name: Mapped[str] = mapped_column(Text, nullable=False)          # who
    note: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # how


class Clash(Exception):
    """A unique code or foreign key refused the write; .what is a short reason for the controller's message."""
    def __init__(self, what: str):
        super().__init__(what)                                       # message = reason only, never row values
        self.what = what                                             # "duplicate" or "in_use"


class HistoryRepo:
    """Every read and write of the history tables."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    # ---------- generic ----------
    def get(self, cls, row_id: uuid.UUID):
        return self.db.get(cls, row_id)                              # None when missing

    def by_code(self, cls, code: str):
        return self.db.scalars(select(cls).where(cls.code == code)).first()   # None when missing

    def save(self, row) -> Any:
        """Insert or update one row and commit; Clash("duplicate") on a taken code."""
        self.db.add(row)                                             # new or changed
        try:
            self.db.commit()                                         # one row per call
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("duplicate") from e                          # code taken / bad FK
        self.db.refresh(row)                                         # server defaults
        return row                                                   # what the DB holds

    def remove(self, row) -> None:
        """Delete one row (children cascade); Clash("in_use") when a RESTRICT FK refuses."""
        self.db.delete(row)                                          # mark
        try:
            self.db.commit()                                         # gone
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("in_use") from e                             # e.g. figure still on a page

    # ---------- lists ----------
    def eras(self) -> list[Era]:
        return list(self.db.scalars(select(Era).order_by(Era.sort, Era.code)))   # admin order

    def sites(self) -> list[Site]:
        return list(self.db.scalars(select(Site).order_by(Site.sort, Site.code)))   # admin order

    def event_of(self, site_id: uuid.UUID) -> list[Event]:
        return list(self.db.scalars(select(Event).where(Event.site_id == site_id)
                                    .order_by(Event.sort, Event.code)))   # in site order

    def event_counts(self) -> dict:
        """site_id -> (all, live) event counts, for the site list."""
        rows = self.db.execute(select(Event.site_id, func.count(), func.count().filter(Event.live))
                               .group_by(Event.site_id)).all()   # one row per site
        return {r[0]: (r[1], r[2]) for r in rows}                    # id -> (n, live)

    def figures(self) -> list[Figure]:
        return list(self.db.scalars(select(Figure).order_by(Figure.code)))   # by code

    def pages(self, event_id: uuid.UUID) -> list[EventPage]:
        return list(self.db.scalars(select(EventPage).where(EventPage.event_id == event_id)
                                    .order_by(EventPage.page_no)))   # swipe order

    def page_figures(self, page_ids: list) -> list[EventPageFigure]:
        if not page_ids:                                             # nothing asked
            return []
        return list(self.db.scalars(select(EventPageFigure).where(EventPageFigure.page_id.in_(page_ids))
                                    .order_by(EventPageFigure.sort)))   # left to right

    def levels(self, event_id: uuid.UUID) -> list[RepairLevel]:
        return list(self.db.scalars(select(RepairLevel).where(RepairLevel.event_id == event_id)
                                    .order_by(RepairLevel.level)))   # 1..n

    def victims(self, event_id: uuid.UUID) -> list[Victim]:
        return list(self.db.scalars(select(Victim).where(Victim.event_id == event_id).order_by(Victim.sort)))   # list order

    def event_of_figure(self, figure_id: uuid.UUID) -> list[Event]:
        """Every event whose pages show this figure (出場的史實)."""
        q = (select(Event).join(EventPage, EventPage.event_id == Event.id)
             .join(EventPageFigure, EventPageFigure.page_id == EventPage.id)
             .where(EventPageFigure.figure_id == figure_id).distinct())   # each event once
        return list(self.db.scalars(q))                              # unordered

    # ---------- replace a event's children in one commit ----------
    def replace_pages(self, event_id: uuid.UUID, pages: list[EventPage], figs: list[EventPageFigure]) -> None:
        """All pages and their figures, swapped in one transaction; Clash("duplicate") on a bad figure id."""
        self.db.execute(delete(EventPage).where(EventPage.event_id == event_id))   # old pages (figures cascade)
        self.db.add_all(pages)                                       # new pages
        try:
            self.db.flush()                                          # pages before their figures (FK)
            self.db.add_all(figs)                                    # who is on each page
            self.db.commit()                                         # all or nothing
        except IntegrityError as e:
            self.db.rollback()                                       # nothing changed
            raise Clash("duplicate") from e                          # unknown figure / same figure twice

    def replace_levels(self, event_id: uuid.UUID, rows: list[RepairLevel]) -> None:
        self.db.execute(delete(RepairLevel).where(RepairLevel.event_id == event_id))   # old levels
        self.db.add_all(rows)                                        # new levels
        self.db.commit()                                             # one commit

    def replace_victims(self, event_id: uuid.UUID, rows: list[Victim]) -> None:
        self.db.execute(delete(Victim).where(Victim.event_id == event_id))   # old list
        self.db.add_all(rows)                                        # new list
        self.db.commit()                                             # one commit
```

## 3. `backend/controller/history.py`（新增）

```python
"""Sites, event and figures for the admin site (spec 1-3, 2-1, 2-2, 2-4): edit, go live with checks, import a
template. Nothing is hard-coded: content comes from the admin site or a template json sent through the API.
All DB access through model.history.HistoryRepo."""
from __future__ import annotations                                   # type hints as text

import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import asset                                         # image checks and urls
from helper.errors import AppError                                   # {"code","message"} errors
from model.history import (Clash, Era, Figure, HistoryRepo, Site, RepairLevel, Event, EventPage,
                           EventPageFigure, Victim)                 # Repo + row classes; no sqlalchemy here

SITE_FIELDS = ("name", "date_text", "era_id", "scene_asset_id", "scene_crop", "letter", "reward_maid_id",
                   "reward_clue", "sort", "note")                    # what PATCH may change (not code, not live)
EVENT_FIELDS = ("title", "sort", "mission_cost", "sources", "verified", "preferred_attr", "attr_time")   # idem
FIGURE_FIELDS = ("name", "kana", "title", "historical", "design", "reference_images", "full_asset_id", "bust_crop",
                 "note")                                             # idem


def _s(v):
    return str(v) if v else None                                     # uuid -> text for JSON


def _need(row, what: str):
    if row is None:                                                  # missing id
        raise AppError(404, f"history.no_{what}", "找不到資料")
    return row                                                       # found


def _save(repo: HistoryRepo, row):
    try:
        return repo.save(row)                                        # insert / update
    except Clash as e:
        raise AppError(409, "history.duplicate", "代號已被使用，或指定的資料不存在") from e


def _image(db, asset_id, kind: str) -> dict | None:
    """The picture for the admin site; None when none is set."""
    if not asset_id:                                                 # no picture yet
        return None
    a = asset.get(db, asset_id)                                      # 404 if gone
    if a.kind != kind:                                               # e.g. a maid face as a scene
        raise AppError(400, "history.bad_image_kind", f"這張圖的種類是 {a.kind}，要用 {kind}")
    return {"id": str(a.id), "status": a.status, "width": a.width, "height": a.height,
            "url": f"/api/v1/admin/assets/{a.id}/file"}              # admin url (pending files too)


def _check_image(db, asset_id, kind: str) -> None:
    _image(db, asset_id, kind)                                       # raises when wrong kind / missing


# ---------- eras ----------
def eras(db) -> list[dict]:
    return [{"id": str(e.id), "code": e.code, "name": e.name, "sort": e.sort, "note": e.note}
            for e in HistoryRepo(db).eras()]                         # admin order


def put_era(db, code: str, data: dict) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    e = repo.by_code(Era, code) or Era(id=uuid7(), code=code)        # update or create
    e.name, e.sort, e.note = data["name"], data.get("sort", 0), data.get("note")   # fields
    _save(repo, e)                                                   # commit
    return {"id": str(e.id), "code": e.code, "name": e.name, "sort": e.sort, "note": e.note}   # stored


def delete_era(db, code: str) -> None:
    repo = HistoryRepo(db)                                           # DB access
    repo.remove(_need(repo.by_code(Era, code), "era"))               # sites keep running (SET NULL)


# ---------- sites ----------
def site_row(l: Site, counts: tuple = (0, 0)) -> dict:
    return {"id": str(l.id), "code": l.code, "name": l.name, "date_text": l.date_text, "era_id": _s(l.era_id),
            "scene_asset_id": _s(l.scene_asset_id), "scene_crop": l.scene_crop, "letter": l.letter,
            "reward_maid_id": _s(l.reward_maid_id), "reward_clue": l.reward_clue, "live": l.live, "sort": l.sort,
            "note": l.note, "event_count": counts[0], "event_live": counts[1], "updated_at": l.updated_at}


def sites(db) -> list[dict]:
    repo = HistoryRepo(db)                                           # DB access
    counts = repo.event_counts()                                    # one query for all
    return [site_row(l, counts.get(l.id, (0, 0))) for l in repo.sites()]   # list rows


def create_site(db, code: str, name: str) -> dict:
    return site_row(_save(HistoryRepo(db), Site(id=uuid7(), code=code, name=name)))   # offline at first


def site(db, site_id: uuid.UUID) -> dict:
    """The site with its scene image and every event in full (editor page)."""
    repo = HistoryRepo(db)                                           # DB access
    l = _need(repo.get(Site, site_id), "site")           # 404 if missing
    out = site_row(l, repo.event_counts().get(l.id, (0, 0)))    # base fields
    out["scene"] = _image(db, l.scene_asset_id, "scene")             # picture
    out["event"] = [event_full(db, s) for s in repo.event_of(l.id)]   # children
    return out                                                       # whole tree


def patch_site(db, site_id: uuid.UUID, data: dict) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    l = _need(repo.get(Site, site_id), "site")           # 404 if missing
    if "scene_asset_id" in data:                                     # a new picture
        _check_image(db, data["scene_asset_id"], "scene")            # right kind
    for k in SITE_FIELDS:                                        # only allowed fields
        if k in data:                                                # only what was sent
            setattr(l, k, data[k])                                   # change it
    if l.live:                                                       # a live site must stay complete
        _site_ready(db, repo, l)                                 # raises if an edit broke it
    _save(repo, l)                                                   # commit
    return site(db, l.id)                                        # editor view


def delete_site(db, site_id: uuid.UUID) -> None:
    repo = HistoryRepo(db)                                           # DB access
    l = _need(repo.get(Site, site_id), "site")           # 404 if missing
    if l.live:                                                       # players may be drawn it
        raise AppError(409, "history.live", "請先停用這個地點")
    repo.remove(l)                                                   # event cascade


def _site_ready(db, repo: HistoryRepo, l: Site) -> None:
    """Raises with every missing item listed when the site cannot be live."""
    miss = []                                                        # what is missing
    if not l.name.strip():                                           # 名稱
        miss.append("名稱")
    if not l.date_text.strip():                                      # 日期
        miss.append("日期")
    if not l.letter.strip():                                         # 信
        miss.append("信")
    img = _image(db, l.scene_asset_id, "scene")                      # 場景插圖
    if not img or img["status"] != "approved":                       # must be approved
        miss.append("已核准的場景插圖")
    if not any(s.live for s in repo.event_of(l.id)):                # something to play
        miss.append("至少 1 個已上線的史實")
    if miss:                                                         # cannot go live
        raise AppError(409, "history.not_ready", "還不能上線，缺少：" + "、".join(miss))


def set_site_live(db, site_id: uuid.UUID, live: bool) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    l = _need(repo.get(Site, site_id), "site")           # 404 if missing
    if live:                                                         # going live
        _site_ready(db, repo, l)                                 # every check
    l.live = live                                                    # switch
    _save(repo, l)                                                   # commit
    return site(db, l.id)                                        # editor view


# ---------- event ----------
def event_full(db, s: Event) -> dict:
    """One event with pages (and the figures on them), repair levels and victims."""
    repo = HistoryRepo(db)                                           # DB access
    pages = repo.pages(s.id)                                         # swipe order
    figs: dict = {}                                                  # page id -> figures
    for f in repo.page_figures([p.id for p in pages]):               # one query
        figs.setdefault(f.page_id, []).append({"figure_id": str(f.figure_id), "sort": f.sort, "role": f.role})
    return {"id": str(s.id), "code": s.code, "site_id": str(s.site_id), "title": s.title, "sort": s.sort,
            "mission_cost": s.mission_cost, "sources": s.sources, "verified": s.verified,
            "preferred_attr": s.preferred_attr, "attr_time": s.attr_time, "live": s.live,
            "pages": [{"page_no": p.page_no, "kind": p.kind, "scene_asset_id": _s(p.scene_asset_id),
                       "scene": _image(db, p.scene_asset_id, "scene"), "scene_crop": p.scene_crop,
                       "time_text": p.time_text, "place_text": p.place_text, "body": p.body,
                       "figures": figs.get(p.id, [])} for p in pages],
            "levels": [{"level": r.level, "cost": r.cost, "minutes": r.minutes} for r in repo.levels(s.id)],
            "victims": [{"name": v.name, "note": v.note} for v in repo.victims(s.id)]}


def create_event(db, site_id: uuid.UUID, code: str, title: str) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    _need(repo.get(Site, site_id), "site")               # parent exists
    return event_full(db, _save(repo, Event(id=uuid7(), code=code, title=title, site_id=site_id)))   # offline


def get_event(db, event_id: uuid.UUID) -> dict:
    return event_full(db, _need(HistoryRepo(db).get(Event, event_id), "event"))   # 404 if missing


def patch_event(db, event_id: uuid.UUID, data: dict) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    for k in EVENT_FIELDS:                                          # only allowed fields
        if k in data:                                                # only what was sent
            setattr(s, k, data[k])                                   # change it
    if s.live:                                                       # live must stay complete
        _event_ready(db, repo, s)                                   # raises if broken
    _save(repo, s)                                                   # commit
    return event_full(db, s)                                        # editor view


def delete_event(db, event_id: uuid.UUID) -> None:
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    if s.live:                                                       # playable now
        raise AppError(409, "history.live", "請先停用這個史實")
    repo.remove(s)                                                   # pages, levels, victims cascade


def put_pages(db, event_id: uuid.UUID, pages: list[dict]) -> dict:
    """Replace every page. Page numbers are given by list order (1..n)."""
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    rows, figs = [], []                                              # new pages, their figures
    for i, p in enumerate(pages, start=1):                           # list order = page number
        if p.get("scene_asset_id"):                                  # picture given
            _check_image(db, p["scene_asset_id"], "scene")           # right kind
        row = EventPage(id=uuid7(), event_id=s.id, page_no=i, kind=p["kind"],
                         scene_asset_id=p.get("scene_asset_id"), scene_crop=p.get("scene_crop"),
                         time_text=p.get("time_text", ""), place_text=p.get("place_text", ""),
                         body=p.get("body", ""))                     # one page
        rows.append(row)                                             # keep
        figs += [EventPageFigure(page_id=row.id, figure_id=f["figure_id"], sort=j, role=f.get("role", ""))
                 for j, f in enumerate(p.get("figures", []))]        # who is on it, left to right
    if s.live:                                                       # live: check the new pages first
        _pages_ok(db, rows)                                          # raises before anything changes
    try:
        repo.replace_pages(s.id, rows, figs)                         # one commit
    except Clash as e:
        raise AppError(409, "history.bad_figure", "人物不存在，或同一頁放了兩次") from e
    return event_full(db, s)                                        # editor view


def put_levels(db, event_id: uuid.UUID, levels: list[dict]) -> dict:
    """Replace the repair levels; level numbers by list order (1..n)."""
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    if s.live and not levels:                                        # a live event needs at least one
        raise AppError(409, "history.not_ready", "已上線的史實至少要有 1 個修復等級")
    repo.replace_levels(s.id, [RepairLevel(event_id=s.id, level=i, cost=r["cost"], minutes=r["minutes"])
                               for i, r in enumerate(levels, start=1)])   # one commit
    return event_full(db, s)                                        # editor view


def put_victims(db, event_id: uuid.UUID, victims: list[dict]) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    repo.replace_victims(s.id, [Victim(id=uuid7(), event_id=s.id, sort=i, name=v["name"], note=v.get("note", ""))
                                for i, v in enumerate(victims)])     # one commit
    return event_full(db, s)                                        # editor view


def _pages_ok(db, pages: list) -> list[str]:
    """Missing items of a page list (time_place first, rift last, history between, approved scenes); raises."""
    miss = []                                                        # what is wrong
    kinds = [p.kind for p in pages]                                  # in order
    if len(kinds) < 3 or kinds[0] != "time_place" or kinds[-1] != "rift" or \
            any(k != "history" for k in kinds[1:-1]):                # 1 time_place, ≥1 history, 1 rift
        miss.append("頁面順序：第 1 頁時間地點、中間至少 1 頁歷史、最後 1 頁斷紋")
    for p in pages:                                                  # every page
        img = _image(db, p.scene_asset_id, "scene")                  # its picture
        if not img or img["status"] != "approved":                   # must be approved
            miss.append(f"第 {p.page_no} 頁的已核准場景圖")
    if miss:                                                         # broken
        raise AppError(409, "history.not_ready", "還不能上線，缺少：" + "、".join(miss))
    return miss                                                      # empty


def _event_ready(db, repo: HistoryRepo, s: Event) -> None:
    miss = []                                                        # what is missing
    if not s.sources:                                                # 出處
        miss.append("出處")
    if not s.verified:                                               # 史實查證
        miss.append("勾選「已查證」")
    if not repo.levels(s.id):                                        # 修復等級
        miss.append("至少 1 個修復等級")
    if miss:                                                         # report these first
        raise AppError(409, "history.not_ready", "還不能上線，缺少：" + "、".join(miss))
    _pages_ok(db, repo.pages(s.id))                                  # then the pages


def set_event_live(db, event_id: uuid.UUID, live: bool) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    s = _need(repo.get(Event, event_id), "event")                 # 404 if missing
    if live:                                                         # going live
        _event_ready(db, repo, s)                                   # every check
    else:                                                            # going offline
        loc = repo.get(Site, s.site_id)                      # its site
        others = [x for x in repo.event_of(loc.id) if x.live and x.id != s.id]   # other live event
        if loc.live and not others:                                  # would leave a live site empty
            raise AppError(409, "history.last_live", "這是地點最後一個已上線的史實，請先停用地點")
    s.live = live                                                    # switch
    _save(repo, s)                                                   # commit
    return event_full(db, s)                                        # editor view


# ---------- figures ----------
def figure_row(db, f: Figure, full: bool = False) -> dict:
    out = {"id": str(f.id), "code": f.code, "name": f.name, "kana": f.kana, "title": f.title,
           "full_asset_id": _s(f.full_asset_id), "full": _image(db, f.full_asset_id, "figure"),
           "bust_crop": f.bust_crop, "updated_at": f.updated_at}     # list fields
    if full:                                                         # editor: everything
        out.update(historical=f.historical, design=f.design, reference_images=f.reference_images, note=f.note,
                   event=[{"id": str(s.id), "code": s.code, "title": s.title}
                           for s in HistoryRepo(db).event_of_figure(f.id)])   # 出場的史實
    return out                                                       # view


def figures(db) -> list[dict]:
    return [figure_row(db, f) for f in HistoryRepo(db).figures()]    # by code


def create_figure(db, code: str, name: str) -> dict:
    return figure_row(db, _save(HistoryRepo(db), Figure(id=uuid7(), code=code, name=name)), True)   # empty person


def get_figure(db, figure_id: uuid.UUID) -> dict:
    return figure_row(db, _need(HistoryRepo(db).get(Figure, figure_id), "figure"), True)   # 404 if missing


def patch_figure(db, figure_id: uuid.UUID, data: dict) -> dict:
    repo = HistoryRepo(db)                                           # DB access
    f = _need(repo.get(Figure, figure_id), "figure")                 # 404 if missing
    if data.get("full_asset_id"):                                    # a new picture
        _check_image(db, data["full_asset_id"], "figure")            # right kind
    for k in FIGURE_FIELDS:                                          # only allowed fields
        if k in data:                                                # only what was sent
            setattr(f, k, data[k])                                   # change it
    return figure_row(db, _save(repo, f), True)                      # commit + editor view


def delete_figure(db, figure_id: uuid.UUID) -> None:
    repo = HistoryRepo(db)                                           # DB access
    try:
        repo.remove(_need(repo.get(Figure, figure_id), "figure"))    # RESTRICT while on a page
    except Clash as e:
        raise AppError(409, "history.figure_in_use", "這位人物還在史實頁面上，請先從頁面移除") from e


# ---------- template import ----------
def import_template(db, t: dict) -> dict:
    """Create or update eras, figures, sites and event by code from a template (data/eras/*.json).
    Never switches anything live; live rows are left alone."""
    repo = HistoryRepo(db)                                           # DB access
    n = {"eras": 0, "figures": 0, "sites": 0, "event": 0, "skipped_live": 0}   # what happened
    for e in t.get("eras", []):                                      # eras first (sites point at them)
        put_era(db, e["code"], e)                                    # upsert
        n["eras"] += 1                                               # count
    for f in t.get("figures", []):                                   # figures (pages point at them)
        row = repo.by_code(Figure, f["code"]) or Figure(id=uuid7(), code=f["code"], name=f["name"])   # upsert
        for k in FIGURE_FIELDS:                                      # copy what the template has
            if k in f and not k.endswith("_asset_id") and k != "bust_crop":   # images are set in the admin site
                setattr(row, k, f[k])                                # copy
        _save(repo, row)                                             # commit
        n["figures"] += 1                                            # count
    for loc in t.get("sites", []):                               # then sites
        l = repo.by_code(Site, loc["code"])                      # existing?
        if l is not None and l.live:                                 # never overwrite live content
            n["skipped_live"] += 1                                   # report it
            continue                                                 # next site
        l = l or Site(id=uuid7(), code=loc["code"], name=loc["name"])   # new
        era = repo.by_code(Era, loc["era"]) if loc.get("era") else None   # by code
        l.name, l.date_text, l.letter = loc["name"], loc.get("date_text", ""), loc.get("letter", "")   # text
        l.reward_clue, l.era_id, l.sort = loc.get("reward_clue", ""), era.id if era else None, loc.get("sort", 0)
        _save(repo, l)                                               # commit
        n["sites"] += 1                                          # count
        for i, sd in enumerate(loc.get("event", [])):               # its event
            s = repo.by_code(Event, sd["code"])                     # existing?
            if s is not None and s.live:                             # never overwrite live content
                n["skipped_live"] += 1                               # report it
                continue                                             # next event
            s = s or Event(id=uuid7(), code=sd["code"], title=sd["title"], site_id=l.id)   # new
            s.title, s.sort, s.site_id = sd["title"], sd.get("sort", i), l.id   # fields
            s.mission_cost, s.sources = sd.get("mission_cost", 0), sd.get("sources", [])
            s.preferred_attr, s.attr_time = sd.get("preferred_attr"), sd.get("attr_time", [])
            _save(repo, s)                                           # commit
            pages = [{**p, "figures": [{"figure_id": _need(repo.by_code(Figure, f["code"]), "figure").id,
                                        "role": f.get("role", "")} for f in p.get("figures", [])]}
                     for p in sd.get("pages", [])]                   # figure codes -> ids
            put_pages(db, s.id, pages)                               # replace pages
            put_levels(db, s.id, sd.get("levels", []))               # replace levels
            put_victims(db, s.id, sd.get("victims", []))             # replace victims
            n["event"] += 1                                         # count
    return n                                                         # summary for the admin site
```

## 4. `backend/router/history.py`（新增）

```python
"""Admin API for eras, sites, event and figures (spec 1-3, 2-1, 2-2, 2-4). Player routes come with the play
modules later."""
import uuid                                                          # path ids
from typing import Any, Literal, Optional                            # body types

from fastapi import APIRouter, Body, Depends, Path                   # routes; Path checks the code in the URL
from pydantic import BaseModel, Field                                # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import history                                       # the logic
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # X-Admin-Key or Access

router = APIRouter(tags=["history"])                                 # no player routes yet
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only
CODE = r"^[a-z][a-z0-9_]{0,63}$"                                     # SITE_ID / EVENT_ID / figure code


class Crop(BaseModel):
    x: int = Field(..., ge=0)                                        # left, source px
    y: int = Field(..., ge=0)                                        # top
    w: int = Field(..., gt=0)                                        # width
    h: int = Field(..., gt=0)                                        # height


class Source(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)            # what it is
    url: Optional[str] = Field(None, max_length=2000)                # link, if any


class AttrTime(BaseModel):
    attr_min: int = Field(..., ge=0)                                 # attribute at least this
    time_pct: int = Field(..., ge=1, le=1000)                        # repair time in % of the level's minutes


class EraIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)             # 時代名
    sort: int = 0                                                    # list order
    note: Optional[str] = Field(None, max_length=2000)               # admin note


class NewIn(BaseModel):
    code: str = Field(..., pattern=CODE)                             # stable id
    name: str = Field(..., min_length=1, max_length=200)             # shown name / title


class SitePatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)  # 名稱
    date_text: Optional[str] = Field(None, max_length=100)           # 日期
    era_id: Optional[uuid.UUID] = None                               # 時代
    scene_asset_id: Optional[uuid.UUID] = None                       # 場景插圖
    scene_crop: Optional[Crop] = None                                # 裁切
    letter: Optional[str] = Field(None, max_length=10000)            # 信
    reward_maid_id: Optional[uuid.UUID] = None                       # ★5 女僕
    reward_clue: Optional[str] = Field(None, max_length=2000)        # 線索
    sort: Optional[int] = None                                       # list order
    note: Optional[str] = Field(None, max_length=2000)               # admin note


class EventPatch(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)  # 名稱
    sort: Optional[int] = None                                       # order
    mission_cost: Optional[int] = Field(None, ge=0)                  # 任務經費
    sources: Optional[list[Source]] = Field(None, max_length=50)     # 出處
    verified: Optional[bool] = None                                  # 已查證
    preferred_attr: Optional[Literal["str", "int", "end"]] = None    # 偏好屬性
    attr_time: Optional[list[AttrTime]] = Field(None, max_length=50)  # 屬性對時間


class PageFigure(BaseModel):
    figure_id: uuid.UUID                                             # who
    role: str = Field("", max_length=500)                            # role in this event


class PageIn(BaseModel):
    kind: Literal["time_place", "history", "rift"]                   # page type
    scene_asset_id: Optional[uuid.UUID] = None                       # scene image
    scene_crop: Optional[Crop] = None                                # crop
    time_text: str = Field("", max_length=200)                       # page 1
    place_text: str = Field("", max_length=200)                      # page 1
    body: str = Field("", max_length=10000)                          # text
    figures: list[PageFigure] = Field([], max_length=10)             # people on the page


class LevelIn(BaseModel):
    cost: int = Field(..., ge=0)                                     # coins
    minutes: int = Field(..., ge=0)                                  # base time


class VictimIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)             # who
    note: str = Field("", max_length=2000)                           # how


class FigurePatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)  # 名字
    kana: Optional[str] = Field(None, max_length=200)                # 讀音
    title: Optional[str] = Field(None, max_length=500)               # 身分
    historical: Optional[dict[str, Any]] = None                      # 歷史資料與出處
    design: Optional[dict[str, Any]] = None                          # 外觀設定
    reference_images: Optional[list[dict[str, Any]]] = Field(None, max_length=50)   # 參考圖
    full_asset_id: Optional[uuid.UUID] = None                        # 全身圖
    bust_crop: Optional[Crop] = None                                 # 半身裁切
    note: Optional[str] = Field(None, max_length=2000)               # admin note


def _set(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)                          # only fields the admin sent; uuids stay uuid


# ---------- eras ----------
@admin_router.get("/eras")
def list_eras(db: Session = Depends(get_db)) -> list[dict]:
    return history.eras(db)


@admin_router.put("/eras/{code}")
def put_era(body: EraIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return history.put_era(db, code, body.model_dump())              # bad code: 422 before we get here


@admin_router.delete("/eras/{code}")
def delete_era(code: str, db: Session = Depends(get_db)) -> dict:
    history.delete_era(db, code)
    return {"ok": True}


# ---------- sites ----------
@admin_router.get("/sites")
def list_sites(db: Session = Depends(get_db)) -> list[dict]:
    return history.sites(db)


@admin_router.post("/sites")
def create_site(body: NewIn, db: Session = Depends(get_db)) -> dict:
    return history.create_site(db, body.code, body.name)


@admin_router.get("/sites/{site_id}")
def get_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return history.site(db, site_id)


@admin_router.patch("/sites/{site_id}")
def patch_site(site_id: uuid.UUID, body: SitePatch, db: Session = Depends(get_db)) -> dict:
    return history.patch_site(db, site_id, _set(body))


@admin_router.delete("/sites/{site_id}")
def delete_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    history.delete_site(db, site_id)
    return {"ok": True}


@admin_router.post("/sites/{site_id}/live")
def site_live(site_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return history.set_site_live(db, site_id, live)


# ---------- event ----------
@admin_router.post("/sites/{site_id}/event")
def create_event(site_id: uuid.UUID, body: NewIn, db: Session = Depends(get_db)) -> dict:
    return history.create_event(db, site_id, body.code, body.name)


@admin_router.get("/event/{event_id}")
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return history.get_event(db, event_id)


@admin_router.patch("/event/{event_id}")
def patch_event(event_id: uuid.UUID, body: EventPatch, db: Session = Depends(get_db)) -> dict:
    return history.patch_event(db, event_id, _set(body))


@admin_router.delete("/event/{event_id}")
def delete_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    history.delete_event(db, event_id)
    return {"ok": True}


@admin_router.put("/event/{event_id}/pages")
def put_pages(event_id: uuid.UUID, pages: list[PageIn] = Body(..., embed=True, max_length=20),
              db: Session = Depends(get_db)) -> dict:
    return history.put_pages(db, event_id, [p.model_dump() for p in pages])   # uuids stay uuid


@admin_router.put("/event/{event_id}/levels")
def put_levels(event_id: uuid.UUID, levels: list[LevelIn] = Body(..., embed=True, max_length=50),
               db: Session = Depends(get_db)) -> dict:
    return history.put_levels(db, event_id, [l.model_dump() for l in levels])


@admin_router.put("/event/{event_id}/victims")
def put_victims(event_id: uuid.UUID, victims: list[VictimIn] = Body(..., embed=True, max_length=100),
                db: Session = Depends(get_db)) -> dict:
    return history.put_victims(db, event_id, [v.model_dump() for v in victims])


@admin_router.post("/event/{event_id}/live")
def event_live(event_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return history.set_event_live(db, event_id, live)


# ---------- figures ----------
@admin_router.get("/figures")
def list_figures(db: Session = Depends(get_db)) -> list[dict]:
    return history.figures(db)


@admin_router.post("/figures")
def create_figure(body: NewIn, db: Session = Depends(get_db)) -> dict:
    return history.create_figure(db, body.code, body.name)


@admin_router.get("/figures/{figure_id}")
def get_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return history.get_figure(db, figure_id)


@admin_router.patch("/figures/{figure_id}")
def patch_figure(figure_id: uuid.UUID, body: FigurePatch, db: Session = Depends(get_db)) -> dict:
    return history.patch_figure(db, figure_id, _set(body))


@admin_router.delete("/figures/{figure_id}")
def delete_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    history.delete_figure(db, figure_id)
    return {"ok": True}


# ---------- template ----------
@admin_router.post("/history/import")
def import_template(template: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return history.import_template(db, template)                     # body = a data/eras/*.json file
```

## 5. `backend/controller/asset.py`（修改，只列改動的段落；其他不動）

```python
import base64                                                        # NEW: uploaded files arrive as base64
import binascii                                                      # NEW: bad base64 error type

MANSION_KINDS = ("exterior", "floor_plan", "room")
HISTORY_KINDS = ("scene", "figure")                                  # NEW: owned through the history tables (0013)
UPLOAD_MAX = 15 * 1024 * 1024                                        # NEW: 15 MB per uploaded image


def origin(db, data: dict) -> dict:
    """Whose file this is, kept for good: owner links are cut (SET NULL) when an owner is deleted."""
    if data["kind"] in HISTORY_KINDS:                                # NEW: no owner column; remember the upload
        return {"history": {"kind": data["kind"], "filename": data.get("filename") or ""}}   # NEW
    need = ("mansion_id",) if data["kind"] in MANSION_KINDS else ("maid_id", "outfit_id")
    ...                                                              # unchanged


def _image_size(raw: bytes) -> tuple[str, int, int]:                 # NEW
    """(extension, width, height) of a PNG or JPEG from its header; AppError for anything else."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":    # PNG: IHDR is the first chunk
        return "png", int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")   # width, height
    if raw[:2] == b"\xff\xd8":                                       # JPEG: walk the markers to a SOF
        i = 2                                                        # after SOI
        while i + 9 < len(raw):                                      # room for a SOF header
            if raw[i] != 0xFF:                                       # lost sync: not a JPEG we can read
                break
            marker, size = raw[i + 1], int.from_bytes(raw[i + 2:i + 4], "big")   # marker and segment length
            if marker in (0xC0, 0xC1, 0xC2):                         # baseline / extended / progressive frame
                return "jpg", int.from_bytes(raw[i + 7:i + 9], "big"), int.from_bytes(raw[i + 5:i + 7], "big")
            i += 2 + size                                            # next segment
    raise AppError(400, "asset.bad_image", "只收 PNG 或 JPEG 圖檔")


def upload(db, kind: str, filename: str, data_b64: str) -> Asset:   # NEW
    """An image uploaded from the admin site: saved under ASSET_ROOT/history/, registered and approved at once
    (the owner uploads it). Same file twice: the existing asset is returned."""
    if kind not in HISTORY_KINDS:                                    # only history images are uploaded
        raise AppError(400, "asset.bad_kind", "只能上傳場景圖或人物圖")
    try:
        raw = base64.b64decode(data_b64, validate=True)              # the file
    except (binascii.Error, ValueError) as e:
        raise AppError(400, "asset.bad_base64", "檔案內容不是 base64") from e
    if not raw or len(raw) > UPLOAD_MAX:                             # empty / too big
        raise AppError(400, "asset.too_big", "檔案是空的或超過 15 MB")
    ext, w, h = _image_size(raw)                                     # PNG / JPEG only
    digest = hashlib.sha256(raw).hexdigest()                         # content name
    path = root() / "history" / f"{digest}.{ext}"                    # one file per content
    same = AssetRepo(db).by_path(str(path))                          # uploaded before?
    if same is not None:                                             # same content: reuse
        return same
    path.parent.mkdir(parents=True, exist_ok=True)                   # first upload
    path.write_bytes(raw)                                            # on the 19 TB disk
    a = register(db, {"kind": kind, "path": str(path), "sha256": digest, "model": "upload", "width": w,
                      "height": h, "filename": filename[:200]})     # pending row
    return review(db, a.id, "approved", "管理員上傳")                 # the owner uploaded it


def search(db, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100, kind=None) -> list[Asset]:
    return AssetRepo(db).search(status, maid_id, mansion_id, outfit_id, limit, kind)   # CHANGED: + kind
```

## 6. `backend/model/asset.py`（修改，只列改動的兩個方法）

```python
    def search(self, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100,
               kind=None) -> list[Asset]:                            # CHANGED: + kind
        q = select(Asset).order_by(Asset.created_at.desc()).limit(min(max(limit, 1), 500))   # newest first, capped
        for col, v in ((Asset.status, status), (Asset.maid_id, maid_id), (Asset.mansion_id, mansion_id),
                       (Asset.outfit_id, outfit_id), (Asset.kind, kind)):   # CHANGED: + kind
            if v is not None:                                        # only the filters given
                q = q.where(col == v)
        return list(self.db.scalars(q))

    def by_path(self, path: str) -> Optional[Asset]:                 # NEW
        return self.db.scalars(select(Asset).where(Asset.path == path)).first()   # path is unique
```

## 7. `backend/router/asset.py`（修改，只列改動的段落）

```python
class UploadIn(BaseModel):                                           # NEW
    kind: str                                                        # scene / figure
    filename: str = Field("", max_length=200)                        # original name, kept in origin
    data_b64: str = Field(..., max_length=21 * 1024 * 1024)          # ≈15 MB file as base64


@admin_router.post("/assets/upload")                                 # NEW
def upload(body: UploadIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.upload(db, body.kind, body.filename, body.data_b64))


@admin_router.get("/assets")
def search(status: str | None = Query(None), maid_id: uuid.UUID | None = Query(None),
           mansion_id: uuid.UUID | None = Query(None), outfit_id: uuid.UUID | None = Query(None),
           kind: str | None = Query(None),                           # CHANGED: + kind
           limit: int = Query(100), db: Session = Depends(get_db)) -> list[dict]:
    return [asset.admin_view(a) for a in asset.search(db, status, maid_id, mansion_id, outfit_id, limit, kind)]
```
另外 `from pydantic import BaseModel` 改成 `from pydantic import BaseModel, Field`。
`/assets/upload` 要放在 `/assets/{asset_id}` 前面，FastAPI 才不會把 upload 當成編號。

## 8. `backend/main.py`（修改兩行）

```python
from router import asset, history, maid, mansion, pbl, player       # noqa: E402 - CHANGED: + history
for mod in (maid, mansion, player, pbl, asset, history):             # CHANGED: + history (/api/v1/admin/sites ...)
```

## 9. `backend/data/eras/atago.json`（新增）

`figures` 三位的 `historical`、`design`（含 `detail`、`prompt`）、`reference_images`，寫檔時從老闆 Mac 的
`~/Downloads/main_characters_atago.json` 原樣複製，不改字。`time_thief_atago` 不放這裡，留給斷紋模組。
沒有資料的欄位留空，下面列出的就是全部內容（三位人物的三個 JSON 欄位除外）：

```json
{
  "eras": [{"code": "azuchi_momoyama", "name": "安土桃山時代", "sort": 0}],
  "figures": [
    {"code": "akechi_mitsuhide", "name": "明智光秀", "kana": "あけち みつひで", "title": "",
     "historical": "（原樣複製）", "design": "（原樣複製）", "reference_images": "（原樣複製）"},
    {"code": "satomura_joha", "name": "里村紹巴", "kana": "さとむら じょうは", "title": "",
     "historical": "（原樣複製）", "design": "（原樣複製）", "reference_images": "（原樣複製）"},
    {"code": "itokuin_gyoyu", "name": "威德院行祐", "kana": "いとくいん ぎょうゆう", "title": "",
     "historical": "（原樣複製）", "design": "（原樣複製）", "reference_images": "（原樣複製）"}
  ],
  "sites": [{
    "code": "honnoji", "name": "京都・本能寺之變", "date_text": "", "era": "azuchi_momoyama", "letter": "",
    "event": [{
      "code": "atago_renga", "title": "愛宕山連歌會", "mission_cost": 0, "sources": [], "attr_time": [],
      "pages": [
        {"kind": "time_place", "time_text": "1582 年 5 月 27 日", "place_text": "愛宕山威德院"},
        {"kind": "history", "body": "", "figures": [
          {"code": "akechi_mitsuhide", "role": "吟出發句「ときは今天が下しる五月かな」的人，連歌會的發起者"},
          {"code": "itokuin_gyoyu", "role": "愛宕山威德院的僧人，連歌會的主人，作第二句（脇句）「水上まさる庭の夏山」"},
          {"code": "satomura_joha", "role": "當時連歌界第一人者，愛宕百韻作第三句"}]},
        {"kind": "rift", "body": ""}
      ],
      "levels": [], "victims": []
    }]
  }]
}
```
人物的 `role` 是 json 裡各人 `role` 欄位的原文。

## 10. `backend/tests/test_history.py`（新增）

```python
"""Sites / event / figures: create, edit, go-live checks, figure in use, template import, image upload.
Rows use unique test codes and are deleted afterwards; uploaded images go to a temp ASSET_ROOT (approved asset rows
stay, as the asset guard requires — throwaway DB only)."""
import base64                                                        # upload body
import struct                                                        # build a tiny PNG
import zlib                                                          # PNG checksums / data

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete                                        # cleanup

from conftest import tkey                                            # unique codes
from core.database import SessionLocal                               # cleanup session
from main import api                                                 # the app
from model.history import Era, Figure, Site                     # rows to clean

client = TestClient(api)                                             # one client
A = "/api/v1/admin"                                                  # admin prefix


def png(w: int = 4, h: int = 6) -> str:
    """A real w×h PNG as base64 (no Pillow needed)."""
    def chunk(t, d):                                                 # length + type + data + crc
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\x00" + b"\x80" * (w * 3) for _ in range(h))    # filter byte + grey RGB rows
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")     # whole file
    return base64.b64encode(data).decode()                           # body field


@pytest.fixture
def made(admin_h, tmp_path, monkeypatch):                            # codes this test made
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                  # uploads land in a temp dir
    m = {"eras": [], "figures": [], "sites": []}                 # filled by the test
    yield m                                                          # run the test
    with SessionLocal() as db:                                       # cleanup, only ours
        db.execute(delete(Site).where(Site.code.in_(m["sites"])))   # event/pages cascade first
        db.execute(delete(Figure).where(Figure.code.in_(m["figures"])))   # then figures (no page left)
        db.execute(delete(Era).where(Era.code.in_(m["eras"])))       # eras
        db.commit()                                                  # done


def scene(admin_h, w=4, h=6) -> str:
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "filename": "t.png", "data_b64": png(w, h)},
                    headers=admin_h)                                 # upload
    assert r.status_code == 200, r.text                              # stored
    assert r.json()["status"] == "approved" and r.json()["width"] == w   # approved, size from the header
    return r.json()["id"]                                            # asset id


def test_upload_rejects_non_images(admin_h, made):
    bad = base64.b64encode(b"GIF89a....").decode()                   # not PNG / JPEG
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "data_b64": bad}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_image"   # refused
    r = client.post(f"{A}/assets/upload", json={"kind": "face", "data_b64": png()}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_kind"   # maid kinds not uploadable


def test_event_live_needs_everything(admin_h, made):
    lc, sc, fc = tkey("l"), tkey("s"), tkey("f")                     # unique codes
    made["sites"].append(lc)                                     # cleanup
    made["figures"].append(fc)                                       # cleanup
    loc = client.post(f"{A}/sites", json={"code": lc, "name": "測試地點"}, headers=admin_h).json()   # create
    s = client.post(f"{A}/sites/{loc['id']}/event", json={"code": sc, "name": "測試史實"}, headers=admin_h).json()
    r = client.post(f"{A}/event/{s['id']}/live", json={"live": True}, headers=admin_h)   # nothing filled
    assert r.status_code == 409 and "出處" in r.json()["detail"]["message"]   # lists what is missing
    fig = client.post(f"{A}/figures", json={"code": fc, "name": "測試人物"}, headers=admin_h).json()   # a figure
    img = scene(admin_h)                                             # an approved scene
    pages = [{"kind": "time_place", "scene_asset_id": img, "time_text": "1582", "place_text": "某地"},
             {"kind": "history", "scene_asset_id": img, "body": "史實", "figures": [{"figure_id": fig["id"], "role": "主人"}]},
             {"kind": "rift", "scene_asset_id": img, "body": "被改後"}]   # a valid page set
    assert client.put(f"{A}/event/{s['id']}/pages", json={"pages": pages}, headers=admin_h).status_code == 200
    assert client.put(f"{A}/event/{s['id']}/levels", json={"levels": [{"cost": 10, "minutes": 5}]},
                      headers=admin_h).status_code == 200            # one level
    r = client.patch(f"{A}/event/{s['id']}", json={"sources": [{"title": "某書"}], "verified": True},
                     headers=admin_h)                                # sources + verified
    assert r.status_code == 200                                      # saved
    r = client.post(f"{A}/event/{s['id']}/live", json={"live": True}, headers=admin_h)   # now complete
    assert r.status_code == 200 and r.json()["live"] is True         # live
    bad = [pages[0], pages[2]]                                       # no history page
    r = client.put(f"{A}/event/{s['id']}/pages", json={"pages": bad}, headers=admin_h)   # break a live event
    assert r.status_code == 409                                      # refused
    assert len(client.get(f"{A}/event/{s['id']}", headers=admin_h).json()["pages"]) == 3   # unchanged in DB
    r = client.delete(f"{A}/figures/{fig['id']}", headers=admin_h)   # figure is on a page
    assert r.status_code == 409 and r.json()["detail"]["code"] == "history.figure_in_use"   # RESTRICT
    f = client.get(f"{A}/figures/{fig['id']}", headers=admin_h).json()   # 出場的史實
    assert [x["code"] for x in f["event"]] == [sc]                  # derived from the pages


def test_site_live_and_last_event(admin_h, made):
    lc, sc = tkey("l"), tkey("s")                                    # unique codes
    made["sites"].append(lc)                                     # cleanup
    loc = client.post(f"{A}/sites", json={"code": lc, "name": "測試地點"}, headers=admin_h).json()
    r = client.post(f"{A}/sites/{loc['id']}/live", json={"live": True}, headers=admin_h)   # empty
    assert r.status_code == 409 and "信" in r.json()["detail"]["message"]   # lists what is missing
    img = scene(admin_h)                                             # approved scene
    s = client.post(f"{A}/sites/{loc['id']}/event", json={"code": sc, "name": "史實"}, headers=admin_h).json()
    pages = [{"kind": "time_place", "scene_asset_id": img}, {"kind": "history", "scene_asset_id": img},
             {"kind": "rift", "scene_asset_id": img}]                # minimal valid pages
    client.put(f"{A}/event/{s['id']}/pages", json={"pages": pages}, headers=admin_h)   # pages
    client.put(f"{A}/event/{s['id']}/levels", json={"levels": [{"cost": 0, "minutes": 1}]}, headers=admin_h)
    client.patch(f"{A}/event/{s['id']}", json={"sources": [{"title": "書"}], "verified": True}, headers=admin_h)
    assert client.post(f"{A}/event/{s['id']}/live", json={"live": True}, headers=admin_h).status_code == 200
    r = client.patch(f"{A}/sites/{loc['id']}", json={"date_text": "5/27", "letter": "信", "scene_asset_id": img},
                     headers=admin_h)                                # fill the site
    assert r.status_code == 200                                      # saved
    r = client.post(f"{A}/sites/{loc['id']}/live", json={"live": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["live"] is True         # live
    r = client.post(f"{A}/event/{s['id']}/live", json={"live": False}, headers=admin_h)   # last live event
    assert r.status_code == 409 and r.json()["detail"]["code"] == "history.last_live"   # refused
    assert client.delete(f"{A}/sites/{loc['id']}", headers=admin_h).status_code == 409   # live: no delete
    r = client.patch(f"{A}/sites/{loc['id']}", json={"letter": ""}, headers=admin_h)   # break it
    assert r.status_code == 409                                      # refused
    got = client.get(f"{A}/sites/{loc['id']}", headers=admin_h).json()   # read back
    assert got["letter"] == "信"                                     # unchanged in DB


def test_import_template(admin_h, made):
    ec, fc, lc, sc = tkey("e"), tkey("f"), tkey("l"), tkey("s")      # unique codes
    made["eras"].append(ec)                                          # cleanup
    made["figures"].append(fc)
    made["sites"].append(lc)
    t = {"eras": [{"code": ec, "name": "測試時代"}],
         "figures": [{"code": fc, "name": "測試人物", "design": {"prompt": "p"}}],
         "sites": [{"code": lc, "name": "測試地點", "era": ec, "event": [{
             "code": sc, "title": "測試史實",
             "pages": [{"kind": "time_place", "time_text": "1582"},
                       {"kind": "history", "figures": [{"code": fc, "role": "主人"}]}, {"kind": "rift"}]}]}]}
    r = client.post(f"{A}/history/import", json=t, headers=admin_h)  # import
    assert r.status_code == 200 and r.json()["event"] == 1          # one event
    assert client.post(f"{A}/history/import", json=t, headers=admin_h).status_code == 200   # again: upsert, no dupes
    locs = [l for l in client.get(f"{A}/sites", headers=admin_h).json() if l["code"] == lc]   # read back
    assert len(locs) == 1 and locs[0]["live"] is False and locs[0]["event_count"] == 1   # once, offline
    full = client.get(f"{A}/sites/{locs[0]['id']}", headers=admin_h).json()   # whole tree
    page2 = full["event"][0]["pages"][1]                            # the history page
    assert page2["figures"][0]["role"] == "主人"                     # figure linked by code
    figs = [f for f in client.get(f"{A}/figures", headers=admin_h).json() if f["code"] == fc]
    assert client.get(f"{A}/figures/{figs[0]['id']}", headers=admin_h).json()["design"] == {"prompt": "p"}   # copied
```

## 11. 後台網站

### 11-1. `web/apps/admin/src/app/[locale]/layout.tsx`（修改 MENU）

```tsx
const MENU = [
  { key: 'assets', href: '/assets', ready: true },
  { key: 'maids', href: '/maids', ready: true },
  { key: 'sites', href: '/sites', ready: true },             // NEW: 地點與史實 (spec 2)
  { key: 'figures', href: '/figures', ready: true },                 // NEW: 主要人物 (spec 1-3)
  { key: 'outfits', href: null, ready: false },
  { key: 'players', href: null, ready: false },
  { key: 'mansions', href: null, ready: false },
  { key: 'pbl', href: null, ready: false },
  { key: 'words', href: null, ready: false },
  { key: 'settings', href: null, ready: false },
];
```

### 11-2. `web/apps/admin/src/app/[locale]/sites/page.tsx`（新增）

```tsx
'use client';
// 地點與史實: eras (planning only), the site list, new site, import a template json.
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';

type Era = { id: string; code: string; name: string; sort: number };
type Loc = { id: string; code: string; name: string; date_text: string; era_id: string | null; live: boolean;
             event_count: number; event_live: number };

export default function SitesPage() {
  const t = useTranslations('history');                              // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // planning eras
  const [rows, setRows] = useState<Loc[]>([]);                       // sites
  const [error, setError] = useState('');                            // last API error
  const [info, setInfo] = useState('');                              // last import summary
  const [code, setCode] = useState('');                              // new site code
  const [name, setName] = useState('');                              // new site name
  const [eraCode, setEraCode] = useState('');                        // new era code
  const [eraName, setEraName] = useState('');                        // new era name

  const load = useCallback(() => {                                   // read both lists
    setError('');
    api<Era[]>('/eras').then(setEras).catch((e) => setError(e.message));
    api<Loc[]>('/sites').then(setRows).catch((e) => setError(e.message));
  }, []);
  useEffect(() => { load(); }, [load]);                              // on open

  const run = (p: Promise<unknown>) => p.then(load).catch((e) => setError(e.message));   // write then reload

  const addSite = () => run(api('/sites', { method: 'POST', body: JSON.stringify({ code, name }) })
    .then(() => { setCode(''); setName(''); }));                     // clear the form on success
  const addEra = () => run(api(`/eras/${eraCode}`, { method: 'PUT', body: JSON.stringify({ name: eraName }) })
    .then(() => { setEraCode(''); setEraName(''); }));               // create or rename
  const delEra = (c: string) => confirm(t('confirmDelete')) && run(api(`/eras/${c}`, { method: 'DELETE' }));

  const importFile = async (f: File | undefined) => {                // a data/eras/*.json file
    if (!f) return;                                                  // nothing picked
    try {
      const n = await api<Record<string, number>>('/history/import', { method: 'POST', body: await f.text() });
      setInfo(t('imported', n));                                     // what happened
      load();                                                        // show the new rows
    } catch (e) { setError((e as Error).message); }                  // bad file / API refusal
  };

  const eraName_ = (id: string | null) => eras.find((e) => e.id === id)?.name ?? '—';   // era label

  return (
    <div className="space-y-6">
      <h1 className="text-lg font-bold">{t('title')}</h1>
      {error && <div className="rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
      {info && <div className="rounded bg-green-50 p-2 text-sm text-green-700">{info}</div>}

      <section className="rounded border bg-white p-3">
        <h2 className="mb-2 font-bold">{t('sites')}</h2>
        <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
          <input value={code} onChange={(e) => setCode(e.target.value)} placeholder={t('code')} className="rounded border px-2 py-1 font-mono" />
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('name')} className="rounded border px-2 py-1" />
          <button onClick={addSite} disabled={!code || !name} className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40">{t('add')}</button>
          <label className="ml-auto cursor-pointer rounded border px-3 py-1">{t('importTemplate')}
            <input type="file" accept="application/json" className="hidden" onChange={(e) => importFile(e.target.files?.[0])} />
          </label>
        </div>
        <table className="w-full text-sm">
          <thead className="text-left text-slate-500">
            <tr>{['code', 'name', 'date', 'era', 'event', 'live'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((l) => (
              <tr key={l.id} className="border-b">
                <td className="p-2 font-mono"><Link href={`/${locale}/sites/${l.id}`} className="text-blue-700 underline">{l.code}</Link></td>
                <td className="p-2">{l.name}</td>
                <td className="p-2">{l.date_text || '—'}</td>
                <td className="p-2">{eraName_(l.era_id)}</td>
                <td className="p-2">{t('eventCount', { live: l.event_live, n: l.event_count })}</td>
                <td className="p-2">{l.live ? t('isLive') : t('offline')}</td>
              </tr>))}
          </tbody>
        </table>
        {rows.length === 0 && <div className="mt-2 text-sm text-slate-500">{t('empty')}</div>}
      </section>

      <section className="rounded border bg-white p-3">
        <h2 className="mb-1 font-bold">{t('eras')}</h2>
        <p className="mb-2 text-xs text-slate-500">{t('erasHint')}</p>
        <div className="mb-2 flex gap-2 text-sm">
          <input value={eraCode} onChange={(e) => setEraCode(e.target.value)} placeholder={t('code')} className="rounded border px-2 py-1 font-mono" />
          <input value={eraName} onChange={(e) => setEraName(e.target.value)} placeholder={t('name')} className="rounded border px-2 py-1" />
          <button onClick={addEra} disabled={!eraCode || !eraName} className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40">{t('save')}</button>
        </div>
        <ul className="text-sm">
          {eras.map((e) => (
            <li key={e.id} className="flex gap-3 border-b py-1">
              <span className="font-mono">{e.code}</span><span>{e.name}</span>
              <button onClick={() => delEra(e.code)} className="ml-auto text-red-600">{t('delete')}</button>
            </li>))}
        </ul>
      </section>
    </div>
  );
}
```

### 11-3. `web/apps/admin/src/app/[locale]/sites/[id]/page.tsx`（新增）

```tsx
'use client';
// One site: its fields, letter, scene image + crop, live switch; every event with pages, figures, repair levels,
// victims, sources, preferred attribute; phone preview of the swipe pages.
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';
import PhonePreview from '@/components/PhonePreview';

type PageFig = { figure_id: string; role: string };
type Page = { kind: 'time_place' | 'history' | 'rift'; scene_asset_id: string | null; scene: Img | null;
              scene_crop: Crop | null; time_text: string; place_text: string; body: string; figures: PageFig[] };
type Event = { id: string; code: string; title: string; mission_cost: number; sources: { title: string; url?: string | null }[];
                verified: boolean; preferred_attr: 'str' | 'int' | 'end' | null; attr_time: { attr_min: number; time_pct: number }[];
                live: boolean; pages: Page[]; levels: { cost: number; minutes: number }[]; victims: { name: string; note: string }[] };
type Loc = { id: string; code: string; name: string; date_text: string; era_id: string | null; letter: string;
             reward_maid_id: string | null; reward_clue: string; live: boolean; scene: Img | null; scene_crop: Crop | null;
             event: Event[] };
type Era = { id: string; name: string };
type Fig = { id: string; code: string; name: string; full: Img | null; bust_crop: Crop | null };

const PHONE: Crop = { x: 0, y: 0, w: 1290, h: 2796 };                // spec proposal: 9:19.5 frame

export default function SiteEditor() {
  const t = useTranslations('history');                              // labels
  const { id } = useParams<{ id: string }>();                        // site id
  const [loc, setLoc] = useState<Loc | null>(null);                  // the tree
  const [eras, setEras] = useState<Era[]>([]);                       // for the era select
  const [figs, setFigs] = useState<Fig[]>([]);                       // for the figure select
  const [error, setError] = useState('');                            // last API error
  const [newCode, setNewCode] = useState('');                        // new event code
  const [newTitle, setNewTitle] = useState('');                      // new event title

  const load = useCallback(() => {                                   // read everything
    setError('');
    api<Loc>(`/sites/${id}`).then(setLoc).catch((e) => setError(e.message));
    api<Era[]>('/eras').then(setEras).catch(() => {});
    api<Fig[]>('/figures').then(setFigs).catch(() => {});
  }, [id]);
  useEffect(() => { load(); }, [load]);                              // on open

  const call = (path: string, method: string, body: unknown) =>     // write; the answer is the new state
    api(path, { method, body: JSON.stringify(body) }).then(load).catch((e) => setError(e.message));

  if (!loc) return <div className="text-sm text-slate-500">{error || t('loading')}</div>;   // first load

  const patchLoc = (d: Partial<Loc> & { scene_asset_id?: string }) => call(`/sites/${loc.id}`, 'PATCH', d);   // one field at a time

  return (
    <div className="space-y-6">
      <h1 className="text-lg font-bold">{loc.name} <span className="font-mono text-sm text-slate-500">{loc.code}</span></h1>
      {error && <div className="rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}

      <section className="grid gap-3 rounded border bg-white p-3 text-sm md:grid-cols-2">
        <Field label={t('name')} value={loc.name} onSave={(v) => patchLoc({ name: v })} />
        <Field label={t('date')} value={loc.date_text} onSave={(v) => patchLoc({ date_text: v })} />
        <label className="block">{t('era')}
          <select value={loc.era_id ?? ''} onChange={(e) => patchLoc({ era_id: e.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1">
            <option value="">—</option>
            {eras.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
        </label>
        <Field label={t('rewardClue')} value={loc.reward_clue} onSave={(v) => patchLoc({ reward_clue: v })} />
        <Field label={t('rewardMaid')} value={loc.reward_maid_id ?? ''} onSave={(v) => patchLoc({ reward_maid_id: v || null })} mono />
        <Field label={t('letter')} value={loc.letter} onSave={(v) => patchLoc({ letter: v })} area />
        <div>
          <div className="mb-1">{t('scene')}</div>
          <AssetPicker kind="scene" value={loc.scene} onChange={(a) => patchLoc({ scene_asset_id: a })} />
          {loc.scene && <CropBox img={loc.scene} crop={loc.scene_crop} aspect={PHONE.w / PHONE.h}
                                 onSave={(c) => patchLoc({ scene_crop: c })} />}
        </div>
        <div className="flex items-end">
          <button onClick={() => call(`/sites/${loc.id}/live`, 'POST', { live: !loc.live })}
                  className={`rounded px-3 py-1 text-white ${loc.live ? 'bg-red-700' : 'bg-green-700'}`}>
            {loc.live ? t('goOffline') : t('goLive')}
          </button>
        </div>
      </section>

      {loc.event.map((s) => <EventEditor key={s.id} s={s} figs={figs} call={call} />)}

      <section className="flex gap-2 rounded border bg-white p-3 text-sm">
        <input value={newCode} onChange={(e) => setNewCode(e.target.value)} placeholder={t('code')} className="rounded border px-2 py-1 font-mono" />
        <input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder={t('eventTitle')} className="rounded border px-2 py-1" />
        <button disabled={!newCode || !newTitle} className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40"
                onClick={() => call(`/sites/${loc.id}/event`, 'POST', { code: newCode, name: newTitle })
                  .then(() => { setNewCode(''); setNewTitle(''); })}>{t('addEvent')}</button>
      </section>
    </div>
  );
}

function Field({ label, value, onSave, area, mono }: { label: string; value: string; onSave: (v: string) => void;
                                                       area?: boolean; mono?: boolean }) {
  const [v, setV] = useState(value);                                 // local edit
  useEffect(() => setV(value), [value]);                             // reload from the server
  const cls = `mt-1 block w-full rounded border px-2 py-1 ${mono ? 'font-mono' : ''}`;   // input style
  return (
    <label className="block">{label}
      {area ? <textarea value={v} rows={6} onChange={(e) => setV(e.target.value)} onBlur={() => v !== value && onSave(v)} className={cls} />
            : <input value={v} onChange={(e) => setV(e.target.value)} onBlur={() => v !== value && onSave(v)} className={cls} />}
    </label>                                                         // saved when the field loses focus
  );
}

function EventEditor({ s, figs, call }: { s: Event; figs: Fig[]; call: (p: string, m: string, b: unknown) => Promise<unknown> }) {
  const t = useTranslations('history');                              // labels
  const [pages, setPages] = useState<Page[]>(s.pages);               // edited pages
  const [levels, setLevels] = useState(s.levels);                    // edited levels
  const [victims, setVictims] = useState(s.victims);                 // edited victims
  const [sources, setSources] = useState(s.sources);                 // edited sources
  const [attrTime, setAttrTime] = useState(s.attr_time);             // edited attribute table
  const [preview, setPreview] = useState(false);                     // phone preview open
  useEffect(() => { setPages(s.pages); setLevels(s.levels); setVictims(s.victims); setSources(s.sources); setAttrTime(s.attr_time); }, [s]);

  const P = `/event/${s.id}`;                                       // this event's API path
  const setPage = (i: number, d: Partial<Page>) => setPages(pages.map((p, j) => (j === i ? { ...p, ...d } : p)));   // edit one
  const move = (i: number, by: number) => {                          // reorder pages
    const n = [...pages]; const [p] = n.splice(i, 1); n.splice(i + by, 0, p); setPages(n);
  };
  const savePages = () => call(`${P}/pages`, 'PUT', { pages: pages.map(({ scene, ...p }) => p) });   // scene is view-only
  const figName = (fid: string) => figs.find((f) => f.id === fid)?.name ?? fid;   // label

  return (
    <section className="space-y-3 rounded border bg-white p-3 text-sm">
      <div className="flex items-center gap-3">
        <h2 className="font-bold">{s.title}</h2><span className="font-mono text-slate-500">{s.code}</span>
        <span>{s.live ? t('isLive') : t('offline')}</span>
        <button onClick={() => setPreview(true)} className="ml-auto rounded border px-3 py-1">{t('preview')}</button>
        <button onClick={() => call(`${P}/live`, 'POST', { live: !s.live })}
                className={`rounded px-3 py-1 text-white ${s.live ? 'bg-red-700' : 'bg-green-700'}`}>{s.live ? t('goOffline') : t('goLive')}</button>
        {!s.live && <button onClick={() => confirm(t('confirmDelete')) && call(P, 'DELETE', {})} className="text-red-600">{t('delete')}</button>}
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        <Field label={t('eventTitle')} value={s.title} onSave={(v) => call(P, 'PATCH', { title: v })} />
        <Field label={t('missionCost')} value={String(s.mission_cost)} onSave={(v) => call(P, 'PATCH', { mission_cost: Number(v) || 0 })} />
        <label className="block">{t('preferredAttr')}
          <select value={s.preferred_attr ?? ''} onChange={(e) => call(P, 'PATCH', { preferred_attr: e.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1">
            <option value="">—</option><option value="str">{t('attr.str')}</option><option value="int">{t('attr.int')}</option><option value="end">{t('attr.end')}</option>
          </select>
        </label>
      </div>

      <div>
        <div className="mb-1 font-bold">{t('pages')}</div>
        {pages.map((p, i) => (
          <div key={i} className="mb-2 grid gap-2 rounded border p-2 md:grid-cols-[220px_1fr]">
            <div>
              <AssetPicker kind="scene" value={p.scene} onChange={(a, img) => setPage(i, { scene_asset_id: a, scene: img })} />
              {p.scene && <CropBox img={p.scene} crop={p.scene_crop} aspect={PHONE.w / PHONE.h} onSave={(c) => setPage(i, { scene_crop: c })} />}
            </div>
            <div className="space-y-1">
              <div className="flex gap-2">
                <span className="font-bold">{i + 1}.</span>
                <select value={p.kind} onChange={(e) => setPage(i, { kind: e.target.value as Page['kind'] })} className="rounded border px-1">
                  {(['time_place', 'history', 'rift'] as const).map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}
                </select>
                <button disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
                <button disabled={i === pages.length - 1} onClick={() => move(i, 1)}>↓</button>
                <button onClick={() => setPages(pages.filter((_, j) => j !== i))} className="ml-auto text-red-600">{t('remove')}</button>
              </div>
              {p.kind === 'time_place' && <div className="flex gap-2">
                <input value={p.time_text} onChange={(e) => setPage(i, { time_text: e.target.value })} placeholder={t('time')} className="flex-1 rounded border px-2 py-1" />
                <input value={p.place_text} onChange={(e) => setPage(i, { place_text: e.target.value })} placeholder={t('place')} className="flex-1 rounded border px-2 py-1" />
              </div>}
              {p.kind !== 'time_place' && <textarea value={p.body} rows={4} onChange={(e) => setPage(i, { body: e.target.value })}
                                                    placeholder={p.kind === 'rift' ? t('riftText') : t('historyText')} className="w-full rounded border px-2 py-1" />}
              {p.kind === 'history' && <div className="space-y-1">
                {p.figures.map((f, j) => (
                  <div key={j} className="flex gap-2">
                    <span className="w-24 shrink-0">{figName(f.figure_id)}</span>
                    <input value={f.role} onChange={(e) => setPage(i, { figures: p.figures.map((x, k) => (k === j ? { ...x, role: e.target.value } : x)) })}
                           placeholder={t('role')} className="flex-1 rounded border px-2 py-1" />
                    <button onClick={() => setPage(i, { figures: p.figures.filter((_, k) => k !== j) })} className="text-red-600">{t('remove')}</button>
                  </div>))}
                <select value="" onChange={(e) => e.target.value && setPage(i, { figures: [...p.figures, { figure_id: e.target.value, role: '' }] })} className="rounded border px-1">
                  <option value="">{t('addFigure')}</option>
                  {figs.filter((f) => !p.figures.some((x) => x.figure_id === f.id)).map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
                </select>
              </div>}
            </div>
          </div>))}
        <div className="flex gap-2">
          <button onClick={() => setPages([...pages, { kind: 'history', scene_asset_id: null, scene: null, scene_crop: null, time_text: '', place_text: '', body: '', figures: [] }])}
                  className="rounded border px-3 py-1">{t('addPage')}</button>
          <button onClick={savePages} className="rounded bg-slate-800 px-3 py-1 text-white">{t('savePages')}</button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Rows title={t('levels')} rows={levels} setRows={setLevels} blank={{ cost: 0, minutes: 0 }}
              cols={[['cost', t('cost')], ['minutes', t('minutes')]]} numeric onSave={() => call(`${P}/levels`, 'PUT', { levels })} saveLabel={t('save')} />
        <Rows title={t('attrTime')} rows={attrTime} setRows={setAttrTime} blank={{ attr_min: 0, time_pct: 100 }}
              cols={[['attr_min', t('attrMin')], ['time_pct', t('timePct')]]} numeric onSave={() => call(P, 'PATCH', { attr_time: attrTime })} saveLabel={t('save')} />
        <Rows title={t('victims')} rows={victims} setRows={setVictims} blank={{ name: '', note: '' }}
              cols={[['name', t('name')], ['note', t('note')]]} onSave={() => call(`${P}/victims`, 'PUT', { victims })} saveLabel={t('save')} />
        <div>
          <Rows title={t('sources')} rows={sources.map((x) => ({ title: x.title, url: x.url ?? '' }))}
                setRows={(r) => setSources(r)} blank={{ title: '', url: '' }}
                cols={[['title', t('sourceTitle')], ['url', 'URL']]} onSave={() => call(P, 'PATCH', { sources: sources.map((x) => ({ title: x.title, url: x.url || null })) })} saveLabel={t('save')} />
          <label className="mt-2 flex items-center gap-2">
            <input type="checkbox" checked={s.verified} onChange={(e) => call(P, 'PATCH', { verified: e.target.checked })} />{t('verified')}
          </label>
        </div>
      </div>

      {preview && <PhonePreview pages={pages} figs={figs} onClose={() => setPreview(false)} />}
    </section>
  );
}

function Rows<R extends Record<string, string | number>>({ title, rows, setRows, blank, cols, numeric, onSave, saveLabel }: {
  title: string; rows: R[]; setRows: (r: R[]) => void; blank: R; cols: [keyof R & string, string][]; numeric?: boolean;
  onSave: () => void; saveLabel: string }) {
  const set = (i: number, k: keyof R, v: string) =>                   // edit one cell
    setRows(rows.map((r, j) => (j === i ? { ...r, [k]: numeric ? Number(v) || 0 : v } : r)));
  return (
    <div>
      <div className="mb-1 font-bold">{title}</div>
      {rows.map((r, i) => (
        <div key={i} className="mb-1 flex gap-2">
          <span className="w-6 text-slate-500">{i + 1}</span>
          {cols.map(([k, label]) => <input key={k} value={String(r[k])} placeholder={label} onChange={(e) => set(i, k, e.target.value)} className="flex-1 rounded border px-2 py-1" />)}
          <button onClick={() => setRows(rows.filter((_, j) => j !== i))} className="text-red-600">×</button>
        </div>))}
      <div className="flex gap-2">
        <button onClick={() => setRows([...rows, { ...blank }])} className="rounded border px-2">＋</button>
        <button onClick={onSave} className="rounded bg-slate-800 px-3 py-0.5 text-white">{saveLabel}</button>
      </div>
    </div>
  );
}
```

### 11-4. `web/apps/admin/src/app/[locale]/figures/page.tsx`（新增）

```tsx
'use client';
// 主要人物: list, create, edit name / title / historical / design / reference images as JSON, full-body image and the
// chest-up crop shown in the app; shows which event each figure appears in.
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';

type Fig = { id: string; code: string; name: string; kana: string; title: string; full: Img | null; bust_crop: Crop | null;
             historical?: object; design?: object; reference_images?: object[]; note?: string | null;
             event?: { id: string; code: string; title: string }[] };

export default function FiguresPage() {
  const t = useTranslations('history');                              // labels
  const [rows, setRows] = useState<Fig[]>([]);                       // list
  const [cur, setCur] = useState<Fig | null>(null);                  // the one being edited
  const [json, setJson] = useState({ historical: '', design: '', reference_images: '' });   // JSON text boxes
  const [error, setError] = useState('');                            // last API error
  const [code, setCode] = useState('');                              // new figure code
  const [name, setName] = useState('');                              // new figure name

  const load = useCallback(() => { api<Fig[]>('/figures').then(setRows).catch((e) => setError(e.message)); }, []);
  useEffect(() => { load(); }, [load]);                              // on open

  const open = (id: string) => api<Fig>(`/figures/${id}`).then((f) => {   // full row
    setCur(f);                                                       // show it
    setJson({ historical: JSON.stringify(f.historical, null, 2), design: JSON.stringify(f.design, null, 2),
              reference_images: JSON.stringify(f.reference_images, null, 2) });   // editable text
  }).catch((e) => setError(e.message));

  const patch = (d: object) => cur && api<Fig>(`/figures/${cur.id}`, { method: 'PATCH', body: JSON.stringify(d) })
    .then((f) => { setCur(f); setError(''); load(); }).catch((e) => setError(e.message));   // save + refresh

  const saveJson = (k: keyof typeof json) => {                       // one JSON box
    try { patch({ [k]: JSON.parse(json[k]) }); }                      // must be valid JSON
    catch { setError(t('badJson')); }                                // say so, keep the text
  };

  const create = () => api<Fig>('/figures', { method: 'POST', body: JSON.stringify({ code, name }) })
    .then((f) => { setCode(''); setName(''); load(); open(f.id); }).catch((e) => setError(e.message));

  return (
    <div className="grid gap-4 md:grid-cols-[260px_1fr]">
      <div className="space-y-2 text-sm">
        <h1 className="text-lg font-bold">{t('figures')}</h1>
        {rows.map((f) => <button key={f.id} onClick={() => open(f.id)}
                                 className={`block w-full rounded px-2 py-1 text-left ${cur?.id === f.id ? 'bg-slate-800 text-white' : 'bg-white border'}`}>{f.name} <span className="font-mono text-xs">{f.code}</span></button>)}
        <div className="flex gap-1">
          <input value={code} onChange={(e) => setCode(e.target.value)} placeholder={t('code')} className="w-24 rounded border px-2 py-1 font-mono" />
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('name')} className="w-20 flex-1 rounded border px-2 py-1" />
          <button onClick={create} disabled={!code || !name} className="rounded bg-slate-800 px-2 text-white disabled:opacity-40">＋</button>
        </div>
      </div>

      <div className="space-y-3 text-sm">
        {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
        {cur && <>
          <div className="grid gap-2 md:grid-cols-3">
            {(['name', 'kana', 'title'] as const).map((k) => (
              <label key={k} className="block">{t(k === 'title' ? 'figureTitle' : k)}
                <input defaultValue={cur[k]} key={cur.id + k} onBlur={(e) => e.target.value !== cur[k] && patch({ [k]: e.target.value })}
                       className="mt-1 block w-full rounded border px-2 py-1" />
              </label>))}
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <div className="mb-1">{t('fullBody')}</div>
              <AssetPicker kind="figure" value={cur.full} onChange={(a) => patch({ full_asset_id: a })} />
              {cur.full && <CropBox img={cur.full} crop={cur.bust_crop} aspect={1} onSave={(c) => patch({ bust_crop: c })} />}
              <div className="mt-2 text-xs text-slate-500">{t('appearsIn')}：{cur.event?.map((s) => s.title).join('、') || '—'}</div>
            </div>
            <div className="space-y-2">
              {(['historical', 'design', 'reference_images'] as const).map((k) => (
                <label key={k} className="block">{t(`json.${k}`)}
                  <textarea value={json[k]} rows={8} onChange={(e) => setJson({ ...json, [k]: e.target.value })}
                            className="mt-1 block w-full rounded border px-2 py-1 font-mono text-xs" />
                  <button onClick={() => saveJson(k)} className="mt-1 rounded bg-slate-800 px-3 py-0.5 text-white">{t('save')}</button>
                </label>))}
            </div>
          </div>
        </>}
      </div>
    </div>
  );
}
```

### 11-5. `web/apps/admin/src/components/AssetPicker.tsx`（新增）

```tsx
'use client';
// Pick an image for a site / page / figure: upload a PNG or JPEG (approved at once), or paste an asset id.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';

export type Img = { id: string; status: string; width: number | null; height: number | null; url: string };

export default function AssetPicker({ kind, value, onChange }: {
  kind: 'scene' | 'figure'; value: Img | null; onChange: (assetId: string, img: Img) => void }) {
  const t = useTranslations('history');                              // labels
  const [busy, setBusy] = useState(false);                           // uploading
  const [error, setError] = useState('');                            // last error
  const [pasted, setPasted] = useState('');                          // an asset id typed in

  const upload = async (f: File | undefined) => {                    // the chosen file
    if (!f) return;                                                  // nothing picked
    setBusy(true); setError('');                                     // start
    try {
      const b64 = await new Promise<string>((ok, bad) => {           // file -> base64
        const r = new FileReader();
        r.onload = () => ok(String(r.result).split(',')[1]);         // drop the data: prefix
        r.onerror = () => bad(r.error);
        r.readAsDataURL(f);
      });
      const a = await api<{ id: string; status: string; width: number; height: number }>('/assets/upload', {
        method: 'POST', body: JSON.stringify({ kind, filename: f.name, data_b64: b64 }) });   // stored + approved
      onChange(a.id, { ...a, url: `/api/v1/admin/assets/${a.id}/file` });   // tell the parent
    } catch (e) { setError((e as Error).message); }                  // API refusal
    finally { setBusy(false); }                                      // done
  };

  const usePasted = () => api<{ id: string; kind: string; status: string; width: number; height: number }>(`/assets/${pasted}`)
    .then((a) => a.kind === kind ? onChange(a.id, { ...a, url: `/api/v1/admin/assets/${a.id}/file` })
                                 : setError(t('wrongKind', { kind: a.kind })))   // only the right kind
    .catch((e) => setError(e.message));                              // unknown id

  return (
    <div className="space-y-1">
      {value ? <img src={value.url} alt="" className="max-h-48 rounded border" />
             : <div className="flex h-24 items-center justify-center rounded border border-dashed text-slate-400">{t('noImage')}</div>}
      {value && value.status !== 'approved' && <div className="text-xs text-amber-700">{t('notApproved')}</div>}
      <div className="flex flex-wrap gap-1 text-xs">
        <label className="cursor-pointer rounded border px-2 py-0.5">{busy ? t('uploading') : t('upload')}
          <input type="file" accept="image/png,image/jpeg" className="hidden" disabled={busy} onChange={(e) => upload(e.target.files?.[0])} />
        </label>
        <input value={pasted} onChange={(e) => setPasted(e.target.value)} placeholder={t('assetId')} className="w-40 rounded border px-1 font-mono" />
        <button onClick={usePasted} disabled={!pasted} className="rounded border px-2 disabled:opacity-40">{t('use')}</button>
      </div>
      {error && <div className="text-xs text-red-700">{error}</div>}
    </div>
  );
}
```

### 11-6. `web/apps/admin/src/components/CropBox.tsx`（新增）

```tsx
'use client';
// Drag a fixed-aspect crop frame over an image (spec 2-2: scene images to 1290×2796; figures: the chest-up square).
// The crop is saved in source pixels; the file itself is never changed.
import { useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import type { Img } from './AssetPicker';

export type Crop = { x: number; y: number; w: number; h: number };

export default function CropBox({ img, crop, aspect, onSave }: { img: Img; crop: Crop | null; aspect: number;
                                                                 onSave: (c: Crop) => void }) {
  const t = useTranslations('history');                              // labels
  const W = img.width ?? 1, H = img.height ?? 1;                     // source size
  const fit = (): Crop => {                                          // the biggest frame of this aspect, centred
    const w = Math.min(W, Math.round(H * aspect)), h = Math.round(w / aspect);
    return { x: Math.round((W - w) / 2), y: Math.round((H - h) / 2), w, h };
  };
  const [c, setC] = useState<Crop>(crop ?? fit());                   // current frame
  useEffect(() => setC(crop ?? fit()), [img.id, crop]);              // eslint-disable-line react-hooks/exhaustive-deps
  const box = useRef<HTMLDivElement>(null);                          // the shown image box
  const drag = useRef<{ mx: number; my: number; c: Crop; mode: 'move' | 'size' } | null>(null);   // drag start

  const scale = () => (box.current?.clientWidth ?? 1) / W;           // shown px per source px
  const down = (e: React.PointerEvent, mode: 'move' | 'size') => {   // start dragging
    e.stopPropagation(); (e.target as HTMLElement).setPointerCapture(e.pointerId);
    drag.current = { mx: e.clientX, my: e.clientY, c, mode };
  };
  const moveTo = (e: React.PointerEvent) => {                        // while dragging
    const d = drag.current; if (!d) return;                          // not dragging
    const dx = (e.clientX - d.mx) / scale(), dy = (e.clientY - d.my) / scale();   // in source px
    if (d.mode === 'move') {                                         // move inside the image
      setC({ ...d.c, x: Math.round(Math.min(Math.max(0, d.c.x + dx), W - d.c.w)),
                     y: Math.round(Math.min(Math.max(0, d.c.y + dy), H - d.c.h)) });
    } else {                                                         // resize from the corner, aspect kept
      const w = Math.round(Math.max(32, Math.min(d.c.w + dx, W - d.c.x, (H - d.c.y) * aspect)));
      setC({ ...d.c, w, h: Math.round(w / aspect) });
    }
  };
  const s = scale();                                                 // for drawing

  return (
    <div className="mt-2 space-y-1">
      <div ref={box} className="relative w-full max-w-xs select-none" onPointerMove={moveTo} onPointerUp={() => { drag.current = null; }}>
        <img src={img.url} alt="" className="block w-full" draggable={false} />
        <div onPointerDown={(e) => down(e, 'move')} className="absolute cursor-move border-2 border-amber-400 bg-amber-200/20"
             style={{ left: c.x * s, top: c.y * s, width: c.w * s, height: c.h * s }}>
          <div onPointerDown={(e) => down(e, 'size')} className="absolute -bottom-1.5 -right-1.5 h-3 w-3 cursor-nwse-resize bg-amber-500" />
        </div>
      </div>
      <div className="flex gap-2 text-xs">
        <span className="font-mono text-slate-500">{c.x},{c.y} {c.w}×{c.h}</span>
        <button onClick={() => onSave(c)} className="rounded bg-slate-800 px-2 text-white">{t('saveCrop')}</button>
      </div>
    </div>
  );
}
```

### 11-7. `web/apps/admin/src/components/PhonePreview.tsx`（新增）

```tsx
'use client';
// Phone preview of a event's swipe pages as the player would see them (spec 2-4). Scene images are shown with their
// crop; figures as their chest-up crop. The rift page shows the altered text, the maid slot and the button label.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import type { Img } from './AssetPicker';
import type { Crop } from './CropBox';

type Page = { kind: 'time_place' | 'history' | 'rift'; scene: Img | null; scene_crop: Crop | null; time_text: string;
              place_text: string; body: string; figures: { figure_id: string; role: string }[] };
type Fig = { id: string; name: string; full: Img | null; bust_crop: Crop | null };

function Cropped({ img, crop, className }: { img: Img; crop: Crop | null; className: string }) {
  const W = img.width ?? 1, H = img.height ?? 1;                     // source size
  const c = crop ?? { x: 0, y: 0, w: W, h: H };                      // whole image if no crop
  return (
    <div className={`relative overflow-hidden ${className}`} style={{ aspectRatio: `${c.w} / ${c.h}` }}>
      <img src={img.url} alt="" className="absolute max-w-none"
           style={{ width: `${(W / c.w) * 100}%`, left: `${(-c.x / c.w) * 100}%`, top: `${(-c.y / c.h) * 100}%` }} />
    </div>                                                           // the crop window
  );
}

export default function PhonePreview({ pages, figs, onClose }: { pages: Page[]; figs: Fig[]; onClose: () => void }) {
  const t = useTranslations('history');                              // labels
  const [i, setI] = useState(0);                                     // current page
  const p = pages[i];                                                // shown page
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="relative w-[320px] overflow-hidden rounded-[2rem] border-8 border-black bg-black text-white"
           style={{ aspectRatio: '1290 / 2796' }} onClick={(e) => e.stopPropagation()}>
        {p?.scene && <Cropped img={p.scene} crop={p.scene_crop} className="absolute inset-0 w-full" />}
        <div className="absolute inset-x-0 bottom-0 space-y-2 bg-gradient-to-t from-black/90 to-transparent p-4 text-sm">
          {p?.kind === 'time_place' && <><div className="text-lg font-bold">{p.time_text}</div><div>{p.place_text}</div></>}
          {p?.kind === 'history' && <>
            <div className="flex gap-2">
              {p.figures.map((f) => { const g = figs.find((x) => x.id === f.figure_id); return g?.full
                ? <div key={f.figure_id} className="w-16 text-center text-[10px]"><Cropped img={g.full} crop={g.bust_crop} className="w-16 rounded-full" />{g.name}</div>
                : <div key={f.figure_id} className="text-[10px]">{g?.name}</div>; })}
            </div>
            <div className="whitespace-pre-wrap">{p.body}</div>
          </>}
          {p?.kind === 'rift' && <>
            <div className="whitespace-pre-wrap">{p.body}</div>
            <div className="flex h-16 items-center justify-center rounded border border-dashed">{t('maidSlot')}</div>
            <div className="rounded bg-amber-600 py-2 text-center font-bold">{t('sendMaid')}</div>
          </>}
        </div>
        <div className="absolute inset-x-0 top-2 flex justify-center gap-1">
          {pages.map((_, j) => <span key={j} className={`h-1.5 w-1.5 rounded-full ${j === i ? 'bg-white' : 'bg-white/40'}`} />)}
        </div>
        <button disabled={i === 0} onClick={() => setI(i - 1)} className="absolute left-0 top-1/2 px-2 text-2xl disabled:opacity-20">‹</button>
        <button disabled={i >= pages.length - 1} onClick={() => setI(i + 1)} className="absolute right-0 top-1/2 px-2 text-2xl disabled:opacity-20">›</button>
      </div>
    </div>
  );
}
```

### 11-8. `web/apps/admin/src/i18n/locales/*.json`（修改）

每個語言檔的 `menu` 加 `sites`、`figures` 兩個鍵，並新增 `history` 區塊。下面是 zh-TW 的全文；en、ja、zh-CN 用同樣的鍵，
值分別翻成英文、日文、簡體中文（老闆看 zh-TW 就好，另外三份寫檔時照翻）。

```json
"menu": { "...原有鍵不動...": "", "sites": "地點與史實", "figures": "主要人物" },
"history": {
  "title": "地點與史實", "sites": "地點", "eras": "時代", "erasHint": "時代只用來規劃，玩家看不到",
  "figures": "主要人物", "code": "代號", "name": "名稱", "date": "日期", "era": "時代", "event": "史實",
  "live": "狀態", "isLive": "已上線", "offline": "未上線", "goLive": "上線", "goOffline": "停用",
  "add": "新增", "save": "儲存", "delete": "刪除", "remove": "移除", "confirmDelete": "確定刪除？",
  "empty": "還沒有地點", "loading": "讀取中…", "importTemplate": "匯入範本 JSON",
  "imported": "已匯入：時代 {eras}、人物 {figures}、地點 {sites}、史實 {event}；已上線而略過 {skipped_live}",
  "eventCount": "{live}／{n} 已上線", "letter": "信", "scene": "地點場景插圖", "rewardClue": "過關線索",
  "rewardMaid": "過關 ★5 女僕編號", "eventTitle": "史實名稱", "addEvent": "新增史實", "missionCost": "任務經費",
  "preferredAttr": "偏好屬性（不顯示給玩家）", "attr": { "str": "力量", "int": "智慧", "end": "耐力" },
  "pages": "頁面（依滑動順序）", "kind": { "time_place": "時間地點", "history": "歷史", "rift": "斷紋" },
  "time": "時間", "place": "地點", "historyText": "歷史文字", "riftText": "被竄改後的文字", "role": "在這個史實裡的角色",
  "addFigure": "＋加入人物", "addPage": "新增頁面", "savePages": "儲存頁面", "preview": "手機預覽",
  "levels": "修復等級", "cost": "金幣", "minutes": "分鐘", "attrTime": "屬性對修復時間",
  "attrMin": "屬性至少", "timePct": "時間 %", "victims": "受害者", "note": "說明", "sources": "出處",
  "sourceTitle": "來源名稱", "verified": "已查證", "figureTitle": "身分", "kana": "讀音", "fullBody": "全身圖（框選半身像）",
  "appearsIn": "出場的史實", "json": { "historical": "歷史資料與出處（JSON）", "design": "外觀設定（JSON）",
  "reference_images": "參考圖（JSON）" }, "badJson": "JSON 格式不正確，沒有儲存",
  "noImage": "還沒有圖", "notApproved": "這張圖還沒核准，上線前要先核准", "upload": "上傳圖片",
  "uploading": "上傳中…", "assetId": "或貼素材編號", "use": "使用", "wrongKind": "這張圖的種類是 {kind}，不能用在這裡",
  "saveCrop": "儲存裁切", "maidSlot": "女僕空位", "sendMaid": "派女僕・任務經費"
}
```

## 驗證方式（寫完後我做）

1. 在 throwaway DB 跑 `alembic upgrade head`、`alembic downgrade 0012`，再跑一次 `alembic upgrade head`。
2. 跑 `pytest tests/test_history.py`，並跑全部舊測試，確認沒有改壞素材相關的測試。
3. 在 dev 網域的後台實際操作：匯入 atago.json、上傳場景圖、拖裁切框、排頁面、預覽、上線檢查。
   每一步都用 API 讀回資料庫的值核對。
4. migration 套到 dev DB、重啟 API，要先等老闆 OK。
