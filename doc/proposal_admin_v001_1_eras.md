# 提案：後台 v0.01 第 2 步：模組 1「era → site → event＋主要人物」完整程式

取代 `doc/proposal_admin_v001_1_history.md`。舊版的資料表是照一個 json 猜的，和 `backend/data/eras/` 的實際資料對不上，所以重寫。
這份是提案，還沒寫進任何程式檔。

## 做法

- **資料來源**是 `backend/data/eras/`：`eras.json`（27 個時代）、`<era>/era.json`、`<era>/sites/*/site.json`。
  照 `script/seed_modules.py` 的做法，由種子腳本透過管理 API 匯入 DB（CLAUDE.md：資料放 DB 可編輯，經由 API 匯入）。
  匯入後在後台修改，DB 就是正本。
- **資料表的欄位照 site.json**：文字一律是 `{zh, en}` 的 JSONB。頁面種類用 JSON 的 `time_place`、`history`、`thief`，
  偏好屬性用 `strength`、`intelligence`、`endurance`。`boss`、`maids`、`thieves`、`battle_suits`、`weapon_pool`、
  `special_move_pool` 原樣存成 JSONB；斷紋、女僕模組之後會讀它們。
- **修復時間**：企劃書寫「修一級要多久」看女僕在偏好屬性上的等級（A 5 分、B 15 分、C 30 分、D 1 小時、E 2 小時，暫定）。
  所以 event 上只存每級金幣 `repair_costs: [...]`；時間表是全域設定 `repair_minutes_by_grade`，放進 `script/seed/settings.json`，經 API 匯入。
- **一張表放一個東西的所有屬性**（CC 2026-11-26）：event 的頁面、修復金幣、出處、受害者都是 event 那一列的欄位，
  不另開子表；只有要記時間的（例如玩家修復進度）或有其他理由才拆。
- **場景圖**：JSON 裡的 `scene` 是檔名（例如 `01a.jpg`），原樣保留當參考。實際用的圖是 `scene_asset_id`，
  後台上傳或貼素材編號。素材多兩種：`scene`、`figure`，上傳 API 和舊版一樣。

- **主要人物（figure）**：`id` 是系統產生的 uuid7，沒有代號。每位都有中文、英文、日文三種名字 `{zh, en, ja}`。
  頁面上的人物存 figure 的 `id`。site.json 頁面 `characters` 裡現在是名字代號（例如 `akechi_mitsuhide`）和竊賊，
  它們不是我們的 figure id，所以匯入時不存，回應的 `unlinked` 會列出來，之後在後台頁面上選人物連結。
  「出場的史實」從頁面上的 figure id 推出來；人物還在頁面上時不能刪除。

## 上線規則

- **event**：出處至少 1 筆、勾「已查證」、偏好屬性、任務經費、每級修復金幣都有。頁面順序是 `time_place`、`history`（至少 1 頁）、`thief`，
  每頁都要有已核准的場景圖。
- **site**：中文名稱、日期、中文的信都有，場景插圖已核准，底下至少 1 個已上線的 event。
- **停用與匯入**：site 已上線時，不能停用它最後一個已上線的 event；已上線的 site 不能再被匯入覆蓋。

## 檔案

| 檔案 | 新增／修改 | 內容 |
|---|---|---|
| `backend/migrations/versions/0013_eras.py` | 新增 | 4 張表（era、site、event、figure）＋素材加兩種 |
| `backend/model/era.py` | 新增 | 資料表類別＋EraRepo（所有讀寫） |
| `backend/controller/era.py` | 新增 | 匯入、編輯、上線檢查 |
| `backend/router/era.py` | 新增 | 管理 API |
| `backend/controller/asset.py`、`router/asset.py`、`model/asset.py` | 修改 | scene、figure 兩種素材；上傳；依種類搜尋 |
| `backend/main.py` | 修改 | 掛上 era 模組 |
| `backend/tests/test_era.py` | 新增 | 測試 |
| `script/seed_modules.py` | 修改 | 加匯入 `backend/data/eras/` |
| `script/seed/settings.json` | 修改 | 加 `repair_minutes_by_grade` |
| `web/apps/admin/src/app/[locale]/layout.tsx` | 修改 | 選單加「時代・地點・史實」「主要人物」 |
| `web/apps/admin/src/app/[locale]/sites/page.tsx` | 新增 | 依時代列出地點 |
| `web/apps/admin/src/app/[locale]/sites/[id]/page.tsx` | 新增 | 地點＋5 個史實編輯、手機預覽 |
| `web/apps/admin/src/app/[locale]/figures/page.tsx` | 新增 | 主要人物 |
| `web/apps/admin/src/components/AssetPicker.tsx`、`CropBox.tsx`、`PhonePreview.tsx` | 新增 | 選圖、裁切、預覽 |
| `web/apps/admin/src/i18n/locales/*.json` | 修改 | 4 種語言 |

---

## 1. `backend/migrations/versions/0013_eras.py`（新增）

```python
"""Eras -> sites -> events (owner 2026-11-26; pages and repair costs are columns of the event), and the real historical people
(figures) shown on pages. Columns follow backend/data/eras/**.json; text is {zh, en} JSONB. Seeded through the admin API.
Scene and figure images are game.asset rows of two new kinds.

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

CODE = "^[a-z0-9][a-z0-9_]{0,63}$"                                   # honnoji_1582, 04_atago, akechi_mitsuhide
TS = """created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms()"""         # unix ms, as every table


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE game.era (
          id uuid NOT NULL,                                          -- uuid7 from the app
          code text NOT NULL,                                        -- eras.json id, e.g. honnoji_1582
          no integer NOT NULL,                                       -- order in the plan's appendix
          region text NOT NULL,                                      -- japan, china ...
          region_zh text NOT NULL DEFAULT '',                        -- 日本
          name jsonb NOT NULL,                                       -- {{zh, en}}
          years text NOT NULL DEFAULT '',                            -- as written: 1582, 西元前 33–7
          summary jsonb NOT NULL DEFAULT '{{}}'::jsonb,              -- 主要事件 {{zh}}
          women jsonb NOT NULL DEFAULT '{{}}'::jsonb,                -- 女性人物候選 {{zh}}
          {TS},
          CONSTRAINT pk_era PRIMARY KEY (id),
          CONSTRAINT uq_era_code UNIQUE (code),
          CONSTRAINT ck_era_code CHECK (code ~ '{CODE}')
        )""")
    op.execute(f"""
        CREATE TABLE game.site (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- site.json id, e.g. 04_atago
          era_id uuid NOT NULL,                                      -- the era it belongs to
          no integer NOT NULL,                                       -- 1..10 inside the era
          name jsonb NOT NULL,                                       -- {{zh, en}}
          date jsonb NOT NULL DEFAULT '{{}}'::jsonb,                 -- {{calendar, from, to}}
          region text NOT NULL DEFAULT '',                           -- thief ethnicity (figures/rift/templates/traits.json)
          summary jsonb NOT NULL DEFAULT '{{}}'::jsonb,              -- one line {{zh}}
          letter jsonb NOT NULL DEFAULT '{{}}'::jsonb,               -- the former master's letter {{zh}}
          clue jsonb NOT NULL DEFAULT '{{}}'::jsonb,                 -- 過關線索 {{zh}}
          boss jsonb,                                                -- site.json boss, as is
          maids jsonb NOT NULL DEFAULT '{{}}'::jsonb,                -- {{star5, star3_4, star1_2}}
          thieves jsonb NOT NULL DEFAULT '{{}}'::jsonb,              -- {{archetypes, outfit_pool}}
          battle_suits jsonb NOT NULL DEFAULT '[]'::jsonb,           -- maid battle suits of this site
          weapon_pool jsonb NOT NULL DEFAULT '[]'::jsonb,            -- weapons maids / thieves get here
          special_move_pool jsonb NOT NULL DEFAULT '[]'::jsonb,      -- special moves learnable here
          scene_asset_id uuid,                                       -- 地點場景插圖 (asset kind scene)
          scene_crop jsonb,                                          -- {{x, y, w, h}} source px; NULL = whole image
          live boolean NOT NULL DEFAULT false,                       -- false: never drawn as a player's next site
          {TS},
          CONSTRAINT pk_site PRIMARY KEY (id),
          CONSTRAINT uq_site_code UNIQUE (code),
          CONSTRAINT uq_site_era_id_no UNIQUE (era_id, no),
          CONSTRAINT ck_site_code CHECK (code ~ '{CODE}'),
          CONSTRAINT fk_site_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT,
          CONSTRAINT fk_site_scene_asset_id_asset FOREIGN KEY (scene_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute(f"""
        CREATE TABLE game.event (
          id uuid NOT NULL,
          site_id uuid NOT NULL,                                     -- the site it belongs to
          no integer NOT NULL,                                       -- 1..5 inside the site
          title jsonb NOT NULL,                                      -- {{zh}}
          date text,                                                 -- 5/27, NULL when unknown
          altered jsonb NOT NULL DEFAULT '{{}}'::jsonb,              -- after the thief changed it {{zh}}
          prefer text,                                               -- strength / intelligence / endurance
          repair_lines jsonb NOT NULL DEFAULT '[]'::jsonb,           -- 5 maid lines, one per repaired level
          repair_costs jsonb NOT NULL DEFAULT '[]'::jsonb,           -- coins per level: [10000, 60000, ...] (time: by grade)
          pages jsonb NOT NULL DEFAULT '[]'::jsonb,                  -- swipe pages, see the shape below
          mission_cost integer,                                      -- 任務經費 coins; NULL = not set yet
          sources jsonb NOT NULL DEFAULT '[]'::jsonb,                -- [{{title, url}}]
          verified boolean NOT NULL DEFAULT false,                   -- 史實查證
          victims jsonb NOT NULL DEFAULT '[]'::jsonb,                -- [{{name, note}}]
          live boolean NOT NULL DEFAULT false,                       -- false: not playable
          {TS},
          CONSTRAINT pk_event PRIMARY KEY (id),
          CONSTRAINT uq_event_site_id_no UNIQUE (site_id, no),
          CONSTRAINT ck_event_prefer CHECK (prefer IN ('strength', 'intelligence', 'endurance')),
          CONSTRAINT ck_event_mission_cost CHECK (mission_cost >= 0),
          CONSTRAINT fk_event_site_id_site FOREIGN KEY (site_id) REFERENCES game.site (id) ON DELETE CASCADE
        )""")
    op.execute(f"""
        CREATE TABLE game.figure (
          id uuid NOT NULL,
          name jsonb NOT NULL,                                       -- {{zh, en, ja}}: 明智光秀 / Akechi Mitsuhide / 明智光秀
          title jsonb NOT NULL DEFAULT '{{}}'::jsonb,                -- 身分 {{zh}}
          historical jsonb NOT NULL DEFAULT '{{}}'::jsonb,           -- checked facts and sources
          design jsonb NOT NULL DEFAULT '{{}}'::jsonb,               -- look, detail, prompt
          reference_images jsonb NOT NULL DEFAULT '[]'::jsonb,       -- [{{desc, url}}]
          full_asset_id uuid,                                        -- full-body image (asset kind figure)
          bust_crop jsonb,                                           -- {{x, y, w, h}} chest-up crop shown in the app
          {TS},
          CONSTRAINT pk_figure PRIMARY KEY (id),                     -- id = uuid7 made by our system; no code
          CONSTRAINT fk_figure_full_asset_id_asset FOREIGN KEY (full_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # two new kinds
    op.execute("""ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN
                  ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure'))""")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # scene / figure: no owner column
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL)
          OR (kind IN ('scene', 'figure') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL))
        """)                                                         # the era tables point at the asset instead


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
    for t in ("event", "site", "era", "figure"):                     # children first
        op.execute(f"DROP TABLE game.{t}")                           # one table at a time
```

## 2. `backend/model/era.py`（新增）

```python
"""Eras -> sites -> events (pages and repair costs live on the event row), figures; EraRepo: every DB read and write
of them (0013)."""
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
FALSE = sql_text("false")                                            # boolean server default


class Era(IdMixin, AuditMixin, Base):
    __tablename__ = "era"                                            # 時代 (planning only)
    __table_args__ = {"schema": SCHEMA}                              # game.era
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # honnoji_1582
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # appendix order
    region: Mapped[str] = mapped_column(Text, nullable=False)        # japan
    region_zh: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # 日本
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en}
    years: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # as written
    summary: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    women: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}


class Site(IdMixin, AuditMixin, Base):
    __tablename__ = "site"                                           # 地點
    __table_args__ = {"schema": SCHEMA}                              # game.site
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # 04_atago
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)   # parent
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # 1..10
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en}
    date: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {calendar, from, to}
    region: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # thief ethnicity
    summary: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    letter: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    clue: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    boss: Mapped[Optional[Any]] = mapped_column(JSONB)               # as in site.json
    maids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # star5 / star3_4 / star1_2
    thieves: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # archetypes / outfit_pool
    battle_suits: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # maid battle suits
    weapon_pool: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # weapons
    special_move_pool: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # special moves
    scene_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # 場景插圖
    scene_crop: Mapped[Optional[Any]] = mapped_column(JSONB)         # {x, y, w, h}
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # drawable


class Event(IdMixin, AuditMixin, Base):
    __tablename__ = "event"                                          # 史實
    __table_args__ = {"schema": SCHEMA}                              # game.event
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.site.id", ondelete="CASCADE"), nullable=False)   # parent
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # 1..5
    title: Mapped[Any] = mapped_column(JSONB, nullable=False)        # {zh}
    date: Mapped[Optional[str]] = mapped_column(Text)                # 5/27
    altered: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    prefer: Mapped[Optional[str]] = mapped_column(Text)              # strength / intelligence / endurance
    repair_lines: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # 5 x {zh}
    repair_costs: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # coins per level
    pages: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # swipe pages
    mission_cost: Mapped[Optional[int]] = mapped_column(Integer)     # 任務經費
    sources: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{title, url}]
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # 已查證
    victims: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{name, note}]
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # playable


class Figure(IdMixin, AuditMixin, Base):
    __tablename__ = "figure"                                         # 主要人物 (real historical people)
    __table_args__ = {"schema": SCHEMA}                              # game.figure
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en, ja}; id (uuid7) is the identity
    title: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # 身分 {zh}
    historical: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # facts + sources
    design: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # look + prompt
    reference_images: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{desc, url}]
    full_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body
    bust_crop: Mapped[Optional[Any]] = mapped_column(JSONB)          # {x, y, w, h}


class Clash(Exception):
    """A unique code or foreign key refused the write; .what is "duplicate" or "in_use"."""
    def __init__(self, what: str):
        super().__init__(what)                                       # reason only, never row values
        self.what = what                                             # for the controller's message


class EraRepo:
    """Every read and write of game.era, site, event, figure."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, cls, row_id: uuid.UUID):
        return self.db.get(cls, row_id)                              # None when missing

    def by_code(self, cls, code: str):
        return self.db.scalars(select(cls).where(cls.code == code)).first()   # None when missing

    def save(self, row) -> Any:
        """Insert or update one row and commit; Clash("duplicate") on a taken code / number."""
        self.db.add(row)                                             # new or changed
        try:
            self.db.commit()                                         # one row per call
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("duplicate") from e                          # code / (parent, no) taken
        self.db.refresh(row)                                         # server defaults
        return row                                                   # what the DB holds

    def remove(self, row) -> None:
        """Delete one row (children cascade); Clash("in_use") when a RESTRICT FK refuses."""
        self.db.delete(row)                                          # mark
        try:
            self.db.commit()                                         # gone
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("in_use") from e                             # e.g. an era that still has sites

    def eras(self) -> list[Era]:
        return list(self.db.scalars(select(Era).order_by(Era.no)))   # appendix order

    def sites(self, era_id: Optional[uuid.UUID] = None) -> list[Site]:
        q = select(Site).order_by(Site.no)                           # in era order
        if era_id is not None:                                       # one era only
            q = q.where(Site.era_id == era_id)
        return list(self.db.scalars(q))                              # rows

    def events(self, site_id: uuid.UUID) -> list[Event]:
        return list(self.db.scalars(select(Event).where(Event.site_id == site_id).order_by(Event.no)))   # 1..5

    def event_by_no(self, site_id: uuid.UUID, no: int) -> Optional[Event]:
        return self.db.scalars(select(Event).where(Event.site_id == site_id, Event.no == no)).first()   # one event

    def event_counts(self) -> dict:
        """site_id -> (all, live) event counts, for the site list."""
        rows = self.db.execute(select(Event.site_id, func.count(), func.count().filter(Event.live))
                               .group_by(Event.site_id)).all()       # one row per site
        return {r[0]: (r[1], r[2]) for r in rows}                    # id -> (n, live)

    def figures(self) -> list[Figure]:
        return list(self.db.scalars(select(Figure).order_by(Figure.created_at)))   # oldest first

    def events_with_figure(self, figure_id: uuid.UUID) -> list[tuple[Site, Event]]:
        """(site, event) pairs whose pages show this figure (出場的史實)."""
        q = (select(Site, Event).join(Event, Event.site_id == Site.id)
             .where(Event.pages.contains([{"figure_ids": [str(figure_id)]}])))   # JSONB @> [{"figure_ids": ["<uuid>"]}]
        return list(self.db.execute(q).all())                        # unordered

    def drop_events_after(self, site_id: uuid.UUID, keep: int) -> None:
        """Delete events numbered above `keep` (an import with fewer events)."""
        self.db.execute(delete(Event).where(Event.site_id == site_id, Event.no > keep))   # pages cascade
        self.db.commit()                                             # done
```

## 3. `backend/controller/era.py`（新增）

```python
"""Eras -> sites -> events and figures for the admin site (spec 1-3, 2-1, 2-2, 2-4): seed from backend/data/eras
through the API, edit, go live with checks. All DB access through model.era.EraRepo."""
from __future__ import annotations                                   # type hints as text

import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import asset                                         # image checks
from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Clash, Era, EraRepo, Event, Figure, Site     # Repo + row classes; no sqlalchemy here

ERA_FIELDS = ("no", "region", "region_zh", "name", "years", "summary", "women")   # eras.json fields
SITE_FIELDS = ("no", "name", "date", "region", "summary", "letter", "clue", "boss", "maids", "thieves",
               "battle_suits", "weapon_pool", "special_move_pool")   # site.json fields
SITE_EDIT = SITE_FIELDS + ("scene_asset_id", "scene_crop")           # what PATCH may change (not code, era, live)
EVENT_FIELDS = ("title", "date", "altered", "prefer", "repair_lines")   # site.json events[] fields
EVENT_EDIT = EVENT_FIELDS + ("repair_costs", "mission_cost", "sources", "verified", "victims")   # what PATCH may change
PAGE_KEYS = ("no", "kind", "scene", "scene_asset_id", "scene_crop", "figure_ids", "narrative")   # one page in event.pages
FIGURE_FIELDS = ("name", "title", "historical", "design", "reference_images", "full_asset_id", "bust_crop")


def _s(v):
    return str(v) if v else None                                     # uuid -> text for JSON


def _zh(t) -> str:
    return ((t or {}).get("zh") or "").strip()                       # the Chinese text of {zh, en}


def _need(row, what: str):
    if row is None:                                                  # missing id
        raise AppError(404, f"era.no_{what}", "找不到資料")
    return row                                                       # found


def _save(repo: EraRepo, row):
    try:
        return repo.save(row)                                        # insert / update
    except Clash as e:
        raise AppError(409, "era.duplicate", "代號或編號已被使用") from e


def _image(db, asset_id, kind: str, strict: bool = False) -> dict | None:
    """The picture for the admin site; None when none is set. strict (a new choice): 404 when the asset does not
    exist; otherwise a since-deleted pending asset just shows as no picture (pages hold the id, not a foreign key).
    400 when it is the wrong kind."""
    if not asset_id:                                                 # no picture yet
        return None
    try:
        a = asset.get(db, asset_id)                                  # 404 if gone
    except AppError:
        if strict:                                                   # the admin just picked it: say so
            raise
        return None                                                  # stored id of a deleted pending file
    if a.kind != kind:                                               # e.g. a maid face as a scene
        raise AppError(400, "era.bad_image_kind", f"這張圖的種類是 {a.kind}，要用 {kind}")
    return {"id": str(a.id), "status": a.status, "width": a.width, "height": a.height,
            "url": f"/api/v1/admin/assets/{a.id}/file"}              # admin url (pending files too)


def _missing(miss: list[str]) -> None:
    if miss:                                                         # cannot be live
        raise AppError(409, "era.not_ready", "還不能上線，缺少：" + "、".join(miss))


# ---------- eras ----------
def era_view(e: Era) -> dict:
    return {"id": str(e.id), "code": e.code, **{k: getattr(e, k) for k in ERA_FIELDS}}   # every field


def eras(db) -> list[dict]:
    return [era_view(e) for e in EraRepo(db).eras()]                 # appendix order


def put_era(db, code: str, data: dict) -> dict:
    """Create or update one era from eras.json / era.json."""
    repo = EraRepo(db)                                               # DB access
    e = repo.by_code(Era, code) or Era(id=uuid7(), code=code)        # update or create
    for k in ERA_FIELDS:                                             # only known fields
        if k in data:                                                # only what was sent
            setattr(e, k, data[k])                                   # copy
    return era_view(_save(repo, e))                                  # commit


def delete_era(db, code: str) -> None:
    repo = EraRepo(db)                                               # DB access
    try:
        repo.remove(_need(repo.by_code(Era, code), "era"))           # RESTRICT while it has sites
    except Clash as e:
        raise AppError(409, "era.in_use", "這個時代底下還有地點") from e


# ---------- sites ----------
def site_row(s: Site, counts: tuple = (0, 0)) -> dict:
    return {"id": str(s.id), "code": s.code, "era_id": str(s.era_id), **{k: getattr(s, k) for k in SITE_FIELDS},
            "scene_asset_id": _s(s.scene_asset_id), "scene_crop": s.scene_crop, "live": s.live,
            "event_count": counts[0], "event_live": counts[1], "updated_at": s.updated_at}   # list row


def sites(db, era_code: str | None = None) -> list[dict]:
    repo = EraRepo(db)                                               # DB access
    era = _need(repo.by_code(Era, era_code), "era") if era_code else None   # filter
    counts = repo.event_counts()                                     # one query for all
    return [site_row(s, counts.get(s.id, (0, 0))) for s in repo.sites(era.id if era else None)]


def _figure_ids(repo: EraRepo, page: dict, unlinked: list) -> list[str]:
    """Figure ids for a page: given figure_ids, plus seed `characters` entries that are ids of existing figures.
    Anything else (e.g. a placeholder name or a thief) is not stored; it is reported in `unlinked`."""
    out = [str(i) for i in page.get("figure_ids", [])]               # admin site: real ids
    for c in page.get("characters", []):                             # seed: whatever site.json lists
        try:
            fid = uuid.UUID(str(c))                                  # must look like our id
        except ValueError:                                           # e.g. "akechi_mitsuhide"
            fid = None
        if fid and repo.get(Figure, fid) is not None:                # an existing figure
            out.append(str(fid))                                     # link it
        else:                                                        # not a figure of ours
            unlinked.append(str(c))                                  # tell the caller
    return list(dict.fromkeys(out))                                  # no duplicates, order kept


def _page(repo: EraRepo, p: dict, no: int, unlinked: list) -> dict:
    """One page as stored in event.pages (JSON: uuids as text)."""
    out = {"no": no, "kind": p["kind"], "scene": p.get("scene"),    # number, type, file name
           "scene_asset_id": _s(p.get("scene_asset_id")), "scene_crop": p.get("scene_crop"),   # picture + crop
           "figure_ids": _figure_ids(repo, p, unlinked), "narrative": p.get("narrative") or {}}   # people + text
    return {k: out[k] for k in PAGE_KEYS}                            # fixed key order


def site(db, site_id: uuid.UUID) -> dict:
    """The site with its scene and every event in full (editor page)."""
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    out = site_row(s, repo.event_counts().get(s.id, (0, 0)))         # base fields
    out["scene"] = _image(db, s.scene_asset_id, "scene")             # picture
    out["era"] = era_view(repo.get(Era, s.era_id))                   # parent
    out["events"] = [event_full(db, e) for e in repo.events(s.id)]   # children
    return out                                                       # whole tree


def put_site(db, code: str, data: dict) -> dict:
    """Create or update a site and its events from site.json (the seed). A live site is never overwritten."""
    repo = EraRepo(db)                                               # DB access
    era = _need(repo.by_code(Era, data["era"]["id"]), "era")         # parent by code
    s = repo.by_code(Site, code)                                     # existing?
    if s is not None and s.live:                                     # never overwrite live content
        raise AppError(409, "era.live", "這個地點已上線，不能用匯入覆蓋")
    s = s or Site(id=uuid7(), code=code, era_id=era.id, no=data["no"], name=data["name"])   # new
    s.era_id = era.id                                                # parent
    for k in SITE_FIELDS:                                            # site.json fields
        if k in data:                                                # only what was sent
            setattr(s, k, data[k])                                   # copy
    _save(repo, s)                                                   # commit
    events = data.get("events", [])                                  # 5 in the plan
    unlinked: list = []                                              # page characters that are not our figures
    for ed in events:                                                # each event by number
        e = repo.event_by_no(s.id, ed["no"]) or Event(id=uuid7(), site_id=s.id, no=ed["no"], title=ed["title"])
        for k in EVENT_FIELDS:                                       # site.json fields; admin fields kept
            if k in ed:                                              # only what was sent
                setattr(e, k, ed[k])                                 # copy
        old = {p["no"]: p for p in e.pages or []}                    # keep pictures already chosen
        keep = lambda no: {"scene_asset_id": old.get(no, {}).get("scene_asset_id"),   # noqa: E731 - picture chosen
                           "scene_crop": old.get(no, {}).get("scene_crop"),             # its crop
                           "figure_ids": old.get(no, {}).get("figure_ids") or []}       # people linked in the admin site
        e.pages = [_page(repo, {**p, **keep(p["no"])}, p["no"], unlinked) for p in ed.get("pages", [])]   # json + admin
        _save(repo, e)                                               # commit
    repo.drop_events_after(s.id, max((ed["no"] for ed in events), default=0))   # extra old events go
    return {**site(db, s.id), "unlinked": sorted(set(unlinked))}     # editor view + what was not linked


def _site_ready(db, repo: EraRepo, s: Site) -> None:
    miss = []                                                        # what is missing
    if not _zh(s.name):                                              # 名稱
        miss.append("中文名稱")
    if not (s.date or {}).get("from"):                               # 日期
        miss.append("日期")
    if not _zh(s.letter):                                            # 信
        miss.append("信")
    img = _image(db, s.scene_asset_id, "scene")                      # 場景插圖
    if not img or img["status"] != "approved":                       # must be approved
        miss.append("已核准的場景插圖")
    if not any(e.live for e in repo.events(s.id)):                   # something to play
        miss.append("至少 1 個已上線的史實")
    _missing(miss)                                                   # raise if any


def patch_site(db, site_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if data.get("scene_asset_id"):                                   # a new picture
        _image(db, data["scene_asset_id"], "scene", strict=True)     # exists, right kind
    for k in SITE_EDIT:                                              # only allowed fields
        if k in data:                                                # only what was sent
            setattr(s, k, data[k])                                   # change it
    if s.live:                                                       # a live site must stay complete
        _site_ready(db, repo, s)                                     # raises; nothing is committed
    _save(repo, s)                                                   # commit
    return site(db, s.id)                                            # editor view


def set_site_live(db, site_id: uuid.UUID, live: bool) -> dict:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if live:                                                         # going live
        _site_ready(db, repo, s)                                     # every check
    s.live = live                                                    # switch
    _save(repo, s)                                                   # commit
    return site(db, s.id)                                            # editor view


def delete_site(db, site_id: uuid.UUID) -> None:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if s.live:                                                       # players may be sent there
        raise AppError(409, "era.live", "請先停用這個地點")
    repo.remove(s)                                                   # events cascade


# ---------- events ----------
def event_full(db, e: Event) -> dict:
    return {"id": str(e.id), "site_id": str(e.site_id), "no": e.no, **{k: getattr(e, k) for k in EVENT_EDIT},
            "live": e.live,
            "pages": [{**p, "image": _image(db, p.get("scene_asset_id"), "scene")} for p in e.pages]}   # + picture


def _pages_ok(db, pages: list) -> None:
    miss = []                                                        # what is wrong
    kinds = [p["kind"] for p in pages]                               # in order
    if len(kinds) < 3 or kinds[0] != "time_place" or kinds[-1] != "thief" or \
            any(k != "history" for k in kinds[1:-1]):                # time_place, ≥1 history, thief
        miss.append("頁面順序：第 1 頁時間地點、中間至少 1 頁歷史、最後 1 頁竊賊")
    for p in pages:                                                  # every page
        img = _image(db, p.get("scene_asset_id"), "scene")           # its picture
        if not img or img["status"] != "approved":                   # must be approved
            miss.append(f"第 {p['no']} 頁的已核准場景圖")
    _missing(miss)                                                   # raise if any


def _event_ready(db, e: Event) -> None:
    miss = []                                                        # what is missing
    if not e.sources:                                                # 出處
        miss.append("出處")
    if not e.verified:                                               # 史實查證
        miss.append("勾選「已查證」")
    if not e.prefer:                                                 # 偏好屬性 decides the repair time
        miss.append("偏好屬性")
    if e.mission_cost is None:                                       # 任務經費
        miss.append("任務經費")
    if not e.repair_costs:                                           # 修復金幣
        miss.append("每一級的修復金幣")
    _missing(miss)                                                   # these first
    _pages_ok(db, e.pages)                                           # then the pages


def get_event(db, event_id: uuid.UUID) -> dict:
    return event_full(db, _need(EraRepo(db).get(Event, event_id), "event"))   # 404 if missing


def patch_event(db, event_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    for k in EVENT_EDIT:                                             # only allowed fields
        if k in data:                                                # only what was sent
            setattr(e, k, data[k])                                   # change it
    if e.live:                                                       # live must stay complete
        _event_ready(db, e)                                          # raises; nothing committed
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


def put_pages(db, event_id: uuid.UUID, pages: list[dict]) -> dict:
    """Replace every page; page numbers by list order (1..n)."""
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    unlinked: list = []                                              # ids that are not figures
    for p in pages:                                                  # pictures the admin chose
        if p.get("scene_asset_id"):                                  # picture given
            _image(db, p["scene_asset_id"], "scene", strict=True)    # exists, right kind
    rows = [_page(repo, p, i, unlinked) for i, p in enumerate(pages, start=1)]   # list order = page number
    if unlinked:                                                     # admin sent an id that is no figure
        raise AppError(400, "era.no_figure", "頁面上有不存在的人物")
    if e.live:                                                       # live: check before anything changes
        _pages_ok(db, rows)                                          # raises
    e.pages = rows                                                   # the new pages
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


def set_event_live(db, event_id: uuid.UUID, live: bool) -> dict:
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    if live:                                                         # going live
        _event_ready(db, e)                                          # every check
    else:                                                            # going offline
        s = repo.get(Site, e.site_id)                                # its site
        others = [x for x in repo.events(s.id) if x.live and x.id != e.id]   # other live events
        if s.live and not others:                                    # would leave a live site empty
            raise AppError(409, "era.last_live", "這是地點最後一個已上線的史實，請先停用地點")
    e.live = live                                                    # switch
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


# ---------- figures ----------
def figure_row(db, f: Figure, full: bool = False) -> dict:
    out = {"id": str(f.id), "name": f.name, "title": f.title,
           "full_asset_id": _s(f.full_asset_id), "full": _image(db, f.full_asset_id, "figure"),
           "bust_crop": f.bust_crop, "updated_at": f.updated_at}     # list fields
    if full:                                                         # editor: everything
        out.update(historical=f.historical, design=f.design, reference_images=f.reference_images,
                   events=[{"site": s.code, "site_name": s.name, "event_id": str(e.id), "no": e.no, "title": e.title}
                           for s, e in EraRepo(db).events_with_figure(f.id)])   # 出場的史實
    return out                                                       # view


def figures(db) -> list[dict]:
    return [figure_row(db, f) for f in EraRepo(db).figures()]        # oldest first


def create_figure(db, data: dict) -> dict:
    """A new figure; its id is made here (uuid7), never given by the caller."""
    return patch_figure(db, _save(EraRepo(db), Figure(id=uuid7(), name=data["name"])).id, data)   # then the rest


def patch_figure(db, figure_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    f = _need(repo.get(Figure, figure_id), "figure")                 # 404 if missing
    if data.get("full_asset_id"):                                    # a picture
        _image(db, data["full_asset_id"], "figure", strict=True)     # exists, right kind
    for k in FIGURE_FIELDS:                                          # only known fields
        if k in data:                                                # only what was sent
            setattr(f, k, data[k])                                   # copy
    return figure_row(db, _save(repo, f), True)                      # commit + editor view


def get_figure(db, figure_id: uuid.UUID) -> dict:
    return figure_row(db, _need(EraRepo(db).get(Figure, figure_id), "figure"), True)   # 404 if missing


def delete_figure(db, figure_id: uuid.UUID) -> None:
    repo = EraRepo(db)                                               # DB access
    f = _need(repo.get(Figure, figure_id), "figure")                 # 404 if missing
    if repo.events_with_figure(f.id):                                # still on a page
        raise AppError(409, "era.figure_in_use", "這位人物還在史實頁面上，請先從頁面移除")
    repo.remove(f)                                                   # gone
```

## 4. `backend/router/era.py`（新增）

```python
"""Admin API for eras, sites, events and figures (spec 1-3, 2-1, 2-2, 2-4). PUT by code = the seed's upsert.
Player routes come with the play modules later."""
import uuid                                                          # path ids
from typing import Annotated, Any, Literal, Optional                 # body types

from fastapi import APIRouter, Body, Depends, Path, Query            # routes
from pydantic import BaseModel, Field                                # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import era                                           # the logic
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # X-Admin-Key or Access
from helper.errors import AppError                                   # {"code","message"} errors

router = APIRouter(tags=["era"])                                     # no player routes yet
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only
CODE = r"^[a-z0-9][a-z0-9_]{0,63}$"                                  # honnoji_1582, 04_atago
Text = dict[str, Optional[str]]                                      # {zh, en}
Prefer = Literal["strength", "intelligence", "endurance"]            # 偏好屬性


class Crop(BaseModel):
    x: int = Field(..., ge=0)                                        # left, source px
    y: int = Field(..., ge=0)                                        # top
    w: int = Field(..., gt=0)                                        # width
    h: int = Field(..., gt=0)                                        # height


class EraIn(BaseModel):                                              # eras.json entry / era.json
    no: int = Field(..., ge=1)                                       # appendix order
    region: str = Field(..., max_length=50)                          # japan
    region_zh: str = Field("", max_length=50)                        # 日本
    name: Text                                                       # {zh, en}
    years: str = Field("", max_length=50)                            # as written
    summary: Text = {}                                               # {zh}
    women: Text = {}                                                 # {zh}


class PageIn(BaseModel):                                             # site.json events[].pages[] / admin edit
    no: Optional[int] = None                                         # seed: page number; admin: list order
    kind: Literal["time_place", "history", "thief"]                  # page type
    scene: Optional[str] = Field(None, max_length=200)               # file name
    scene_asset_id: Optional[uuid.UUID] = None                       # picture
    scene_crop: Optional[Crop] = None                                # crop
    figure_ids: list[uuid.UUID] = Field([], max_length=20)           # figures on the page (admin site)
    characters: list[str] = Field([], max_length=20)                 # seed: site.json list; only our figure ids are kept
    narrative: Text = {}                                             # {zh}


class EventIn(BaseModel):                                            # site.json events[]
    no: int = Field(..., ge=1)                                       # 1..5
    title: Text                                                      # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Text = {}                                               # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: list[Text] = Field([], max_length=20)              # maid lines
    pages: list[PageIn] = Field([], max_length=20)                   # swipe pages


class SiteIn(BaseModel):                                             # site.json
    era: dict[str, Any]                                              # {id, zh, year}; id picks the era
    no: int = Field(..., ge=1)                                       # 1..10
    name: Text                                                       # {zh, en}
    date: dict[str, Optional[str]] = {}                              # {calendar, from, to}
    region: str = Field("", max_length=50)                           # thief ethnicity
    summary: Text = {}                                               # {zh}
    letter: Text = {}                                                # {zh}
    clue: Text = {}                                                  # {zh}
    boss: Optional[dict[str, Any]] = None                            # as is
    maids: dict[str, Any] = {}                                       # star5 / star3_4 / star1_2
    thieves: dict[str, Any] = {}                                     # archetypes / outfit_pool
    battle_suits: list[dict[str, Any]] = []                          # maid battle suits
    weapon_pool: list[dict[str, Any]] = []                           # weapons
    special_move_pool: list[dict[str, Any]] = []                     # special moves
    events: list[EventIn] = Field([], max_length=20)                 # 5 in the plan


class SitePatch(BaseModel):
    no: Optional[int] = Field(None, ge=1)                            # order in the era
    name: Optional[Text] = None                                      # {zh, en}
    date: Optional[dict[str, Optional[str]]] = None                  # {calendar, from, to}
    region: Optional[str] = Field(None, max_length=50)               # thief ethnicity
    summary: Optional[Text] = None                                   # {zh}
    letter: Optional[Text] = None                                    # {zh}
    clue: Optional[Text] = None                                      # {zh}
    boss: Optional[dict[str, Any]] = None                            # as is
    maids: Optional[dict[str, Any]] = None                           # rosters
    thieves: Optional[dict[str, Any]] = None                         # thief pools
    battle_suits: Optional[list[dict[str, Any]]] = None              # maid battle suits
    weapon_pool: Optional[list[dict[str, Any]]] = None               # weapons
    special_move_pool: Optional[list[dict[str, Any]]] = None         # special moves
    scene_asset_id: Optional[uuid.UUID] = None                       # 場景插圖
    scene_crop: Optional[Crop] = None                                # crop


class Source(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)            # what it is
    url: Optional[str] = Field(None, max_length=2000)                # link


class Victim(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)             # who
    note: str = Field("", max_length=2000)                           # how


class EventPatch(BaseModel):
    title: Optional[Text] = None                                     # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Optional[Text] = None                                   # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: Optional[list[Text]] = Field(None, max_length=20)  # maid lines
    repair_costs: Optional[list[Annotated[int, Field(ge=0)]]] = Field(None, max_length=20)   # coins per level
    mission_cost: Optional[int] = Field(None, ge=0)                  # 任務經費
    sources: Optional[list[Source]] = Field(None, max_length=50)     # 出處
    verified: Optional[bool] = None                                  # 已查證
    victims: Optional[list[Victim]] = Field(None, max_length=100)    # 受害者


class FigureIn(BaseModel):
    name: Optional[Text] = None                                      # {zh, en, ja}
    title: Optional[Text] = None                                     # 身分
    historical: Optional[dict[str, Any]] = None                      # facts + sources
    design: Optional[dict[str, Any]] = None                          # look + prompt
    reference_images: Optional[list[dict[str, Any]]] = Field(None, max_length=50)   # [{desc, url}]
    full_asset_id: Optional[uuid.UUID] = None                        # full body
    bust_crop: Optional[Crop] = None                                 # chest-up crop


def _set(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)                          # only what was sent; uuids stay uuid


# ---------- eras ----------
@admin_router.get("/eras")
def list_eras(db: Session = Depends(get_db)) -> list[dict]:
    return era.eras(db)


@admin_router.put("/eras/{code}")
def put_era(body: EraIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_era(db, code, body.model_dump())


@admin_router.delete("/eras/{code}")
def delete_era(code: str, db: Session = Depends(get_db)) -> dict:
    era.delete_era(db, code)
    return {"ok": True}


# ---------- sites ----------
@admin_router.get("/sites")
def list_sites(era_code: str | None = Query(None), db: Session = Depends(get_db)) -> list[dict]:
    return era.sites(db, era_code)


@admin_router.put("/sites/{code}")                                   # seed: one site.json
def put_site(body: SiteIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_site(db, code, body.model_dump())


@admin_router.get("/sites/by-id/{site_id}")
def get_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.site(db, site_id)


@admin_router.patch("/sites/by-id/{site_id}")
def patch_site(site_id: uuid.UUID, body: SitePatch, db: Session = Depends(get_db)) -> dict:
    return era.patch_site(db, site_id, _set(body))


@admin_router.post("/sites/by-id/{site_id}/live")
def site_live(site_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return era.set_site_live(db, site_id, live)


@admin_router.delete("/sites/by-id/{site_id}")
def delete_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    era.delete_site(db, site_id)
    return {"ok": True}


# ---------- events ----------
@admin_router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.get_event(db, event_id)


@admin_router.patch("/events/{event_id}")
def patch_event(event_id: uuid.UUID, body: EventPatch, db: Session = Depends(get_db)) -> dict:
    return era.patch_event(db, event_id, _set(body))


@admin_router.put("/events/{event_id}/pages")
def put_pages(event_id: uuid.UUID, pages: list[PageIn] = Body(..., embed=True, max_length=20),
              db: Session = Depends(get_db)) -> dict:
    return era.put_pages(db, event_id, [p.model_dump() for p in pages])


@admin_router.post("/events/{event_id}/live")
def event_live(event_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return era.set_event_live(db, event_id, live)


# ---------- figures ----------
@admin_router.get("/figures")
def list_figures(db: Session = Depends(get_db)) -> list[dict]:
    return era.figures(db)


@admin_router.post("/figures")
def create_figure(body: FigureIn, db: Session = Depends(get_db)) -> dict:
    if not body.name or not (body.name.get("zh") or "").strip():     # a figure needs at least its Chinese name
        raise AppError(400, "era.no_name", "請填中文名字")
    return era.create_figure(db, _set(body))                         # id made by the server


@admin_router.patch("/figures/{figure_id}")
def patch_figure(figure_id: uuid.UUID, body: FigureIn, db: Session = Depends(get_db)) -> dict:
    return era.patch_figure(db, figure_id, _set(body))


@admin_router.get("/figures/{figure_id}")
def get_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.get_figure(db, figure_id)


@admin_router.delete("/figures/{figure_id}")
def delete_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    era.delete_figure(db, figure_id)
    return {"ok": True}
```

## 5. `backend/controller/asset.py`（修改，只列改動的段落；其他不動）

```python
import base64                                                        # NEW: uploaded files arrive as base64
import binascii                                                      # NEW: bad base64 error type

MANSION_KINDS = ("exterior", "floor_plan", "room")
HISTORY_KINDS = ("scene", "figure")                                  # NEW: owned through the era tables (0013)
UPLOAD_MAX = 15 * 1024 * 1024                                        # NEW: 15 MB per uploaded image


def origin(db, data: dict) -> dict:
    """Whose file this is, kept for good: owner links are cut (SET NULL) when an owner is deleted."""
    if data["kind"] in HISTORY_KINDS:                                # NEW: no owner column; remember the upload
        return {"upload": {"kind": data["kind"], "filename": data.get("filename") or ""}}   # NEW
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
    """An image uploaded from the admin site: saved under ASSET_ROOT/uploads/, registered and approved at once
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
    path = root() / "uploads" / f"{digest}.{ext}"                    # one file per content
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
from router import asset, era, maid, mansion, pbl, player           # noqa: E402 - CHANGED: + era
for mod in (maid, mansion, player, pbl, asset, era):                 # CHANGED: + era (/api/v1/admin/eras, sites ...)
```

## 9. `script/seed_modules.py`（修改：檔尾加這段）

```python
ERAS = Path(__file__).resolve().parents[1] / "backend" / "data" / "eras"   # era -> site -> event data


def jload(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))                 # one json file


for e in jload(ERAS / "eras.json")["eras"]:                          # 27 eras, appendix order
    call("PUT", f"/eras/{e['id']}", {k: e[k] for k in ("no", "region", "region_zh", "name", "years", "summary",
                                                         "women")})   # upsert by code
for era_json in sorted(ERAS.glob("*/era.json")):                     # eras that have sites
    for site_json in sorted((era_json.parent / "sites").glob("*/site.json")):   # 01_azuchi ... 10_yamazaki
        s = jload(site_json)                                         # one site with its events
        call("PUT", f"/sites/{s['id']}", {k: v for k, v in s.items() if k not in ("_comment", "id")})   # upsert
```
已上線的地點會被 API 擋下（回 409），種子不會覆蓋它，只會印出那一行。

## 10. `script/seed/settings.json`（修改：`settings` 裡加一個鍵）

```json
"repair_minutes_by_grade": {
  "value": {"A": 5, "B": 15, "C": 30, "D": 60, "E": 120},
  "note": "修一級史實要幾分鐘：看派去的女僕在該史實偏好屬性上的等級（企劃書「派女僕修史實」，暫定）"
}
```
EX 等級企劃書沒有寫時間，所以先不放。

## 11. `backend/tests/test_era.py`（新增）

```python
"""Eras / sites / events / figures: seed upsert from a site.json-shaped body, go-live checks, live protection,
image upload. Rows use unique test codes and are deleted afterwards; uploads go to a temp ASSET_ROOT (approved asset
rows stay, as the asset guard requires; throwaway DB only)."""
import base64                                                        # upload body
import json                                                          # read the real seed data
import struct                                                        # build a tiny PNG
import zlib                                                          # PNG data / checksums
from pathlib import Path                                             # repo paths

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete                                        # cleanup

from conftest import tkey                                            # unique codes
from core.database import SessionLocal                               # cleanup session
from main import api                                                 # the app
from model.era import Era, Figure, Site                              # rows to clean

client = TestClient(api)                                             # one client
A = "/api/v1/admin"                                                  # admin prefix
DATA = Path(__file__).resolve().parents[1] / "data" / "eras"         # the real data folder


def png(w: int = 4, h: int = 6) -> str:
    """A real w×h PNG as base64 (no Pillow needed)."""
    def chunk(t, d):                                                 # length + type + data + crc
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\x00" + b"\x80" * (w * 3) for _ in range(h))    # filter byte + grey rows
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")     # whole file
    return base64.b64encode(data).decode()                           # body field


@pytest.fixture
def made(admin_h, tmp_path, monkeypatch):                            # codes this test made
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                  # uploads land in a temp dir
    m = {"eras": [], "sites": [], "figures": []}                     # filled by the test
    yield m                                                          # run the test
    with SessionLocal() as db:                                       # cleanup, only ours
        db.execute(delete(Site).where(Site.code.in_(m["sites"])))    # events / pages cascade
        db.execute(delete(Era).where(Era.code.in_(m["eras"])))       # then eras (RESTRICT)
        db.execute(delete(Figure).where(Figure.id.in_(m["figures"])))   # figures, by the ids we made
        db.commit()                                                  # done


def scene(admin_h) -> str:
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "filename": "t.png", "data_b64": png()},
                    headers=admin_h)                                 # upload
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text   # approved at once
    return r.json()["id"]                                            # asset id


def seed_site(admin_h, made) -> tuple[str, dict]:
    """The real 04_atago/site.json under a test era and test code; returns (site code, editor view)."""
    ec, sc = tkey("e"), tkey("s")                                    # unique codes
    made["eras"].append(ec)                                          # cleanup
    made["sites"].append(sc)                                         # cleanup
    r = client.put(f"{A}/eras/{ec}", json={"no": 999, "region": "japan", "name": {"zh": "測試時代"}}, headers=admin_h)
    assert r.status_code == 200, r.text                              # era stored
    body = json.loads((DATA / "honnoji_1582/sites/04_atago/site.json").read_text(encoding="utf-8"))   # real data
    body = {k: v for k, v in body.items() if k not in ("_comment", "id")}   # as the seed sends it
    body["era"] = {**body["era"], "id": ec}                          # under the test era
    r = client.put(f"{A}/sites/{sc}", json=body, headers=admin_h)    # seed it
    assert r.status_code == 200, r.text                              # stored
    return sc, r.json()                                              # code, view


def test_seed_matches_site_json(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    src = json.loads((DATA / "honnoji_1582/sites/04_atago/site.json").read_text(encoding="utf-8"))
    assert v["name"] == src["name"] and v["date"] == src["date"]     # copied as is
    assert len(v["events"]) == len(src["events"])                    # every event
    e0, s0 = v["events"][0], src["events"][0]                        # 愛宕山連歌會
    assert e0["title"] == s0["title"] and e0["altered"] == s0["altered"]   # text kept
    assert [p["kind"] for p in e0["pages"]] == [p["kind"] for p in s0["pages"]]   # page order
    assert e0["pages"][1]["figure_ids"] == []                       # placeholder names are not figure ids
    assert set(s0["pages"][1]["characters"]) <= set(v["unlinked"])  # ... and are reported back
    assert e0["pages"][0]["scene"] == s0["pages"][0]["scene"]        # file name kept
    r = client.put(f"{A}/sites/{sc}", json={**{k: v2 for k, v2 in src.items() if k not in ("_comment", "id")},
                                            "era": {**src["era"], "id": v["era"]["code"]}}, headers=admin_h)
    assert r.status_code == 200 and len(r.json()["events"]) == len(src["events"])   # again: upsert, no dupes


def test_event_and_site_live(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    sid, e = v["id"], v["events"][0]                                 # site, first event
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": True}, headers=admin_h)   # nothing filled
    assert r.status_code == 409 and "出處" in r.json()["detail"]["message"]   # lists what is missing
    img = scene(admin_h)                                             # approved scene
    pages = [{**p, "scene_asset_id": img} for p in e["pages"]]       # same pages + pictures
    pages = [{k: p[k] for k in ("kind", "scene", "scene_asset_id", "figure_ids", "narrative")} for p in pages]
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": pages}, headers=admin_h).status_code == 200
    r = client.patch(f"{A}/events/{e['id']}", json={"sources": [{"title": "某書"}], "verified": True,
                                                    "prefer": "intelligence", "mission_cost": 50,
                                                    "repair_costs": [100] * 5}, headers=admin_h)   # 5 levels
    assert r.status_code == 200                                      # filled
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["live"] is True         # live
    r = client.put(f"{A}/events/{e['id']}/pages", json={"pages": [pages[0], pages[-1]]}, headers=admin_h)
    assert r.status_code == 409                                      # no history page: refused
    assert len(client.get(f"{A}/events/{e['id']}", headers=admin_h).json()["pages"]) == 3   # unchanged in DB
    r = client.patch(f"{A}/sites/by-id/{sid}", json={"letter": {"zh": "信"}, "scene_asset_id": img}, headers=admin_h)
    assert r.status_code == 200                                      # letter + scene
    r = client.post(f"{A}/sites/by-id/{sid}/live", json={"live": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["live"] is True         # site live
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": False}, headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.last_live"   # last live event
    r = client.put(f"{A}/sites/{sc}", json={"era": {"id": v["era"]["code"]}, "no": 4, "name": {"zh": "x"}},
                   headers=admin_h)                                  # seed over a live site
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.live"   # refused
    assert client.get(f"{A}/sites/by-id/{sid}", headers=admin_h).json()["name"] == v["name"]   # unchanged
    assert client.delete(f"{A}/sites/by-id/{sid}", headers=admin_h).status_code == 409   # live: no delete
    client.post(f"{A}/sites/by-id/{sid}/live", json={"live": False}, headers=admin_h)   # offline for cleanup


def test_figure_on_page_cannot_be_deleted(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    r = client.post(f"{A}/figures", json={"name": {"zh": "測試人物", "en": "Test", "ja": "テスト"}}, headers=admin_h)
    assert r.status_code == 200                                      # created; id made by the server
    f = r.json()                                                     # editor view
    made["figures"].append(f["id"])                                  # cleanup
    e = v["events"][0]                                               # first event
    pages = [{k: p[k] for k in ("kind", "scene", "figure_ids", "narrative")} for p in e["pages"]]   # as stored
    pages[1]["figure_ids"] = [f["id"]]                               # the test figure on page 2
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": pages}, headers=admin_h).status_code == 200
    bad = [dict(pages[0], figure_ids=["01a21118-e876-74e0-ad66-000000000000"])] + pages[1:]   # an id that is no figure
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": bad}, headers=admin_h).status_code == 400
    f = client.get(f"{A}/figures/{f['id']}", headers=admin_h).json()   # read back
    assert f["name"]["ja"] == "テスト" and [x["site"] for x in f["events"]] == [sc]   # 出場的史實 from the pages
    r = client.delete(f"{A}/figures/{f['id']}", headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.figure_in_use"   # still on a page


def test_upload_rejects_non_images(admin_h, made):
    bad = base64.b64encode(b"GIF89a....").decode()                   # not PNG / JPEG
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "data_b64": bad}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_image"   # refused
    r = client.post(f"{A}/assets/upload", json={"kind": "face", "data_b64": png()}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_kind"   # maid kinds not uploadable
```

## 12. 後台網站

### 12-1. `web/apps/admin/src/app/[locale]/layout.tsx`（修改 MENU）

```tsx
const MENU = [
  { key: 'assets', href: '/assets', ready: true },
  { key: 'maids', href: '/maids', ready: true },
  { key: 'sites', href: '/sites', ready: true },                     // NEW: 地點與史實 (era -> site -> event)
  { key: 'figures', href: '/figures', ready: true },                 // NEW: 主要人物 (spec 1-3)
  { key: 'outfits', href: null, ready: false },
  { key: 'players', href: null, ready: false },
  { key: 'mansions', href: null, ready: false },
  { key: 'pbl', href: null, ready: false },
  { key: 'words', href: null, ready: false },
  { key: 'settings', href: null, ready: false },
];
```

### 12-2. `web/apps/admin/src/app/[locale]/sites/page.tsx`（新增）

```tsx
'use client';
// 地點與史實: pick an era (27, appendix order; eras without sites are greyed), list its sites with live counts.
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';

type T = { zh?: string | null; en?: string | null };
type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; summary: T; women: T };
type Site = { id: string; code: string; era_id: string; no: number; name: T; date: { from?: string; to?: string };
              summary: T; live: boolean; event_count: number; event_live: number };

export default function SitesPage() {
  const t = useTranslations('era');                                  // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // all eras
  const [sites, setSites] = useState<Site[]>([]);                    // all sites
  const [cur, setCur] = useState('');                                // chosen era id
  const [error, setError] = useState('');                            // last API error

  useEffect(() => {                                                  // read both lists once
    Promise.all([api<Era[]>('/eras'), api<Site[]>('/sites')])
      .then(([e, s]) => { setEras(e); setSites(s); setCur((s[0]?.era_id) ?? e[0]?.id ?? ''); })   // first era with sites
      .catch((e) => setError(e.message));
  }, []);

  const era = eras.find((e) => e.id === cur);                        // shown era
  const rows = sites.filter((s) => s.era_id === cur);                // its sites
  const has = (id: string) => sites.some((s) => s.era_id === id);    // era has sites?

  return (
    <div className="grid gap-4 md:grid-cols-[240px_1fr]">
      <nav className="space-y-1 text-sm">
        <h1 className="mb-2 text-lg font-bold">{t('title')}</h1>
        {eras.map((e) => (
          <button key={e.id} onClick={() => setCur(e.id)}
                  className={`block w-full rounded px-2 py-1 text-left ${e.id === cur ? 'bg-slate-800 text-white' : has(e.id) ? 'bg-white border' : 'text-slate-400'}`}>
            {e.no}. {e.name.zh} <span className="text-xs">{e.years}</span>
          </button>))}
      </nav>
      <div className="space-y-3 text-sm">
        {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
        {era && <div className="rounded border bg-white p-3">
          <div className="font-bold">{era.name.zh}（{era.region_zh}，{era.years}）</div>
          <div>{era.summary.zh}</div>
          <div className="text-slate-500">{t('women')}：{era.women.zh}</div>
          <div className="text-xs text-slate-400">{t('eraHint')}</div>
        </div>}
        <table className="w-full bg-white">
          <thead className="text-left text-slate-500">
            <tr>{['no', 'name', 'date', 'summary', 'events', 'status'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.id} className="border-b">
                <td className="p-2">{s.no}</td>
                <td className="p-2"><Link href={`/${locale}/sites/${s.id}`} className="text-blue-700 underline">{s.name.zh}</Link></td>
                <td className="p-2">{s.date.from}{s.date.to && s.date.to !== s.date.from ? `–${s.date.to}` : ''}</td>
                <td className="p-2">{s.summary.zh}</td>
                <td className="p-2">{t('eventCount', { live: s.event_live, n: s.event_count })}</td>
                <td className="p-2">{s.live ? t('isLive') : t('offline')}</td>
              </tr>))}
          </tbody>
        </table>
        {era && rows.length === 0 && <div className="text-slate-500">{t('noSites')}</div>}
      </div>
    </div>
  );
}
```

### 12-3. `web/apps/admin/src/app/[locale]/sites/[id]/page.tsx`（新增）

```tsx
'use client';
// One site: name / date / summary / letter / clue, scene + crop, live switch; boss, maids, thieves as JSON;
// its events: title, date, altered, prefer, mission cost, sources + verified, victims, repair costs per level,
// repair lines, pages (kind, scene file, picture + crop, characters, narrative) with a phone preview.
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';
import PhonePreview, { type Fig } from '@/components/PhonePreview';

type T = { zh?: string | null; en?: string | null };
type Page = { kind: 'time_place' | 'history' | 'thief'; scene: string | null; scene_asset_id: string | null;
              image: Img | null; scene_crop: Crop | null; figure_ids: string[]; narrative: T };
type Ev = { id: string; no: number; title: T; date: string | null; altered: T; prefer: string | null; repair_lines: T[];
            mission_cost: number | null; sources: { title: string; url?: string | null }[]; verified: boolean;
            victims: { name: string; note: string }[]; live: boolean; pages: Page[]; repair_costs: number[] };
type Site = { id: string; code: string; no: number; name: T; date: { calendar?: string; from?: string; to?: string };
              region: string; summary: T; letter: T; clue: T; boss: object | null; maids: object; thieves: object;
              battle_suits: object[]; weapon_pool: object[]; special_move_pool: object[];
              scene: Img | null; scene_crop: Crop | null; live: boolean; era: { name: T }; events: Ev[] };

const PHONE = 1290 / 2796;                                           // spec proposal: 9:19.5 frame

export default function SiteEditor() {
  const t = useTranslations('era');                                  // labels
  const { id } = useParams<{ id: string }>();                        // site id
  const [s, setS] = useState<Site | null>(null);                     // the tree
  const [figs, setFigs] = useState<Fig[]>([]);                       // for names and busts
  const [error, setError] = useState('');                            // last API error

  const load = useCallback(() => {                                   // read everything
    api<Site>(`/sites/by-id/${id}`).then((x) => { setS(x); setError(''); }).catch((e) => setError(e.message));
    api<Fig[]>('/figures').then(setFigs).catch(() => {});
  }, [id]);
  useEffect(() => { load(); }, [load]);                              // on open

  const call = (path: string, method: string, body: unknown) =>     // write, then reload
    api(path, { method, body: JSON.stringify(body) }).then(load).catch((e) => setError(e.message));

  if (!s) return <div className="text-sm text-slate-500">{error || t('loading')}</div>;   // first load
  const P = `/sites/by-id/${s.id}`;                                  // this site's API path
  const patch = (d: object) => call(P, 'PATCH', d);                  // one field at a time

  return (
    <div className="space-y-6 text-sm">
      <h1 className="text-lg font-bold">{s.era.name.zh} › {s.no}. {s.name.zh} <span className="font-mono text-slate-500">{s.code}</span></h1>
      {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}

      <section className="grid gap-3 rounded border bg-white p-3 md:grid-cols-2">
        <TextField label={t('name')} value={s.name} langs={['zh', 'en']} onSave={(v) => patch({ name: v })} />
        <label className="block">{t('date')}
          <div className="mt-1 flex gap-1">
            {(['from', 'to'] as const).map((k) => (
              <input key={k} defaultValue={s.date[k] ?? ''} placeholder={t(k)} className="w-24 rounded border px-2 py-1"
                     onBlur={(e) => e.target.value !== (s.date[k] ?? '') && patch({ date: { ...s.date, [k]: e.target.value } })} />))}
          </div>
        </label>
        <TextField label={t('summary')} value={s.summary} onSave={(v) => patch({ summary: v })} />
        <TextField label={t('clue')} value={s.clue} onSave={(v) => patch({ clue: v })} />
        <TextField label={t('letter')} value={s.letter} area onSave={(v) => patch({ letter: v })} />
        <div>
          <div className="mb-1">{t('scene')}</div>
          <AssetPicker kind="scene" value={s.scene} onChange={(a) => patch({ scene_asset_id: a })} />
          {s.scene && <CropBox img={s.scene} crop={s.scene_crop} aspect={PHONE} onSave={(c) => patch({ scene_crop: c })} />}
        </div>
        <JsonField label={t('boss')} value={s.boss} onSave={(v) => patch({ boss: v })} />
        <JsonField label={t('maids')} value={s.maids} onSave={(v) => patch({ maids: v })} />
        <JsonField label={t('thieves')} value={s.thieves} onSave={(v) => patch({ thieves: v })} />
        <JsonField label={t('battleSuits')} value={s.battle_suits} onSave={(v) => patch({ battle_suits: v })} />
        <JsonField label={t('weaponPool')} value={s.weapon_pool} onSave={(v) => patch({ weapon_pool: v })} />
        <JsonField label={t('specialMovePool')} value={s.special_move_pool} onSave={(v) => patch({ special_move_pool: v })} />
        <div className="flex items-end">
          <button onClick={() => call(`${P}/live`, 'POST', { live: !s.live })}
                  className={`rounded px-3 py-1 text-white ${s.live ? 'bg-red-700' : 'bg-green-700'}`}>{s.live ? t('goOffline') : t('goLive')}</button>
        </div>
      </section>

      {s.events.map((e) => <EventEditor key={e.id} e={e} figs={figs} call={call} />)}
    </div>
  );
}

function TextField({ label, value, onSave, area, langs = ['zh'] }: { label: string; value: T; onSave: (v: T) => void;
                                                                     area?: boolean; langs?: ('zh' | 'en')[] }) {
  const [v, setV] = useState<T>(value ?? {});                        // local edit
  useEffect(() => setV(value ?? {}), [value]);                       // reload from the server
  const save = () => JSON.stringify(v) !== JSON.stringify(value ?? {}) && onSave(v);   // only when changed
  return (
    <label className="block">{label}
      {langs.map((l) => area
        ? <textarea key={l} rows={6} value={v[l] ?? ''} onChange={(e) => setV({ ...v, [l]: e.target.value })} onBlur={save} className="mt-1 block w-full rounded border px-2 py-1" />
        : <input key={l} value={v[l] ?? ''} placeholder={l} onChange={(e) => setV({ ...v, [l]: e.target.value })} onBlur={save} className="mt-1 block w-full rounded border px-2 py-1" />)}
    </label>                                                         // saved when the field loses focus
  );
}

function JsonField({ label, value, onSave }: { label: string; value: unknown; onSave: (v: never) => void }) {
  const t = useTranslations('era');                                  // labels
  const [txt, setTxt] = useState(JSON.stringify(value, null, 2));    // editable text
  const [bad, setBad] = useState(false);                             // invalid JSON
  useEffect(() => setTxt(JSON.stringify(value, null, 2)), [value]);  // reload from the server
  const save = () => { try { onSave(JSON.parse(txt) as never); setBad(false); } catch { setBad(true); } };   // must parse
  return (
    <details className="block">
      <summary className="cursor-pointer">{label}</summary>
      <textarea rows={10} value={txt} onChange={(e) => setTxt(e.target.value)} className="mt-1 block w-full rounded border px-2 py-1 font-mono text-xs" />
      {bad && <div className="text-xs text-red-700">{t('badJson')}</div>}
      <button onClick={save} className="mt-1 rounded bg-slate-800 px-3 py-0.5 text-white">{t('save')}</button>
    </details>
  );
}

function EventEditor({ e, figs, call }: { e: Ev; figs: Fig[]; call: (p: string, m: string, b: unknown) => Promise<unknown> }) {
  const t = useTranslations('era');                                  // labels
  const [pages, setPages] = useState<Page[]>(e.pages);               // edited pages
  const [levels, setLevels] = useState(e.repair_costs);              // edited coins per level
  const [sources, setSources] = useState(e.sources);                 // edited sources
  const [victims, setVictims] = useState(e.victims);                 // edited victims
  const [preview, setPreview] = useState(false);                     // phone preview open
  useEffect(() => { setPages(e.pages); setLevels(e.repair_costs); setSources(e.sources); setVictims(e.victims); }, [e]);
  const P = `/events/${e.id}`;                                       // this event's API path
  const setPage = (i: number, d: Partial<Page>) => setPages(pages.map((p, j) => (j === i ? { ...p, ...d } : p)));   // edit one
  const move = (i: number, by: number) => { const n = [...pages]; const [p] = n.splice(i, 1); n.splice(i + by, 0, p); setPages(n); };
  const savePages = () => call(`${P}/pages`, 'PUT', { pages: pages.map(({ image, ...p }) => p) });   // image is view-only
  const figName = (id: string) => figs.find((f) => f.id === id)?.name.zh ?? id;   // id -> name

  return (
    <section className="space-y-3 rounded border bg-white p-3">
      <div className="flex items-center gap-3">
        <h2 className="font-bold">{e.no}. {e.title.zh}</h2>
        <span>{e.live ? t('isLive') : t('offline')}</span>
        <button onClick={() => setPreview(true)} className="ml-auto rounded border px-3 py-1">{t('preview')}</button>
        <button onClick={() => call(`${P}/live`, 'POST', { live: !e.live })}
                className={`rounded px-3 py-1 text-white ${e.live ? 'bg-red-700' : 'bg-green-700'}`}>{e.live ? t('goOffline') : t('goLive')}</button>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <TextField label={t('eventTitle')} value={e.title} onSave={(v) => call(P, 'PATCH', { title: v })} />
        <TextField label={t('altered')} value={e.altered} onSave={(v) => call(P, 'PATCH', { altered: v })} />
        <label className="block">{t('date')}
          <input defaultValue={e.date ?? ''} onBlur={(x) => x.target.value !== (e.date ?? '') && call(P, 'PATCH', { date: x.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1" />
        </label>
        <label className="block">{t('prefer')}
          <select value={e.prefer ?? ''} onChange={(x) => call(P, 'PATCH', { prefer: x.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1">
            <option value="">—</option>
            {(['strength', 'intelligence', 'endurance'] as const).map((a) => <option key={a} value={a}>{t(`attr.${a}`)}</option>)}
          </select>
        </label>
        <label className="block">{t('missionCost')}
          <input type="number" min={0} defaultValue={e.mission_cost ?? ''} onBlur={(x) => call(P, 'PATCH', { mission_cost: x.target.value === '' ? null : Number(x.target.value) })} className="mt-1 block w-full rounded border px-2 py-1" />
        </label>
        <label className="flex items-end gap-2">
          <input type="checkbox" checked={e.verified} onChange={(x) => call(P, 'PATCH', { verified: x.target.checked })} />{t('verified')}
        </label>
      </div>

      <div>
        <div className="mb-1 font-bold">{t('pages')}</div>
        {pages.map((p, i) => (
          <div key={i} className="mb-2 grid gap-2 rounded border p-2 md:grid-cols-[220px_1fr]">
            <div>
              <AssetPicker kind="scene" value={p.image} onChange={(a, img) => setPage(i, { scene_asset_id: a, image: img })} />
              {p.image && <CropBox img={p.image} crop={p.scene_crop} aspect={PHONE} onSave={(c) => setPage(i, { scene_crop: c })} />}
            </div>
            <div className="space-y-1">
              <div className="flex gap-2">
                <span className="font-bold">{i + 1}.</span>
                <select value={p.kind} onChange={(x) => setPage(i, { kind: x.target.value as Page['kind'] })} className="rounded border px-1">
                  {(['time_place', 'history', 'thief'] as const).map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}
                </select>
                <input value={p.scene ?? ''} onChange={(x) => setPage(i, { scene: x.target.value || null })} placeholder={t('sceneFile')} className="w-28 rounded border px-1 font-mono" />
                <button disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
                <button disabled={i === pages.length - 1} onClick={() => move(i, 1)}>↓</button>
                <button onClick={() => setPages(pages.filter((_, j) => j !== i))} className="ml-auto text-red-600">{t('remove')}</button>
              </div>
              <textarea rows={3} value={p.narrative.zh ?? ''} onChange={(x) => setPage(i, { narrative: { ...p.narrative, zh: x.target.value } })}
                        placeholder={t('narrative')} className="w-full rounded border px-2 py-1" />
              <div className="flex flex-wrap items-center gap-1">
                {p.figure_ids.map((c) => (
                  <span key={c} className="rounded bg-slate-100 px-2">{figName(c)}
                    <button onClick={() => setPage(i, { figure_ids: p.figure_ids.filter((x) => x !== c) })} className="ml-1 text-red-600">×</button></span>))}
                <select value="" onChange={(x) => x.target.value && setPage(i, { figure_ids: [...p.figure_ids, x.target.value] })} className="rounded border px-1">
                  <option value="">{t('addCharacter')}</option>
                  {figs.filter((f) => !p.figure_ids.includes(f.id)).map((f) => <option key={f.id} value={f.id}>{f.name.zh}</option>)}
                </select>
              </div>
            </div>
          </div>))}
        <div className="flex gap-2">
          <button onClick={() => setPages([...pages, { kind: 'history', scene: null, scene_asset_id: null, image: null, scene_crop: null, figure_ids: [], narrative: {} }])}
                  className="rounded border px-3 py-1">{t('addPage')}</button>
          <button onClick={savePages} className="rounded bg-slate-800 px-3 py-1 text-white">{t('savePages')}</button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <div className="mb-1 font-bold">{t('levels')}</div>
          {levels.map((c, i) => (
            <div key={i} className="mb-1 flex gap-2">
              <span className="w-12">{t('level', { n: i + 1 })}</span>
              <input type="number" min={0} value={c} onChange={(x) => setLevels(levels.map((y, j) => (j === i ? Number(x.target.value) || 0 : y)))} className="w-28 rounded border px-2" />
              <button onClick={() => setLevels(levels.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setLevels([...levels, 0])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { repair_costs: levels })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
          <div className="mt-1 text-xs text-slate-500">{t('levelsHint')}</div>
        </div>
        <div>
          <div className="mb-1 font-bold">{t('sources')}</div>
          {sources.map((x, i) => (
            <div key={i} className="mb-1 flex gap-1">
              <input value={x.title} placeholder={t('sourceTitle')} onChange={(y) => setSources(sources.map((z, j) => (j === i ? { ...z, title: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <input value={x.url ?? ''} placeholder="URL" onChange={(y) => setSources(sources.map((z, j) => (j === i ? { ...z, url: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <button onClick={() => setSources(sources.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setSources([...sources, { title: '', url: '' }])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { sources: sources.map((x) => ({ title: x.title, url: x.url || null })) })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
        </div>
        <div>
          <div className="mb-1 font-bold">{t('victims')}</div>
          {victims.map((x, i) => (
            <div key={i} className="mb-1 flex gap-1">
              <input value={x.name} placeholder={t('name')} onChange={(y) => setVictims(victims.map((z, j) => (j === i ? { ...z, name: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <input value={x.note} placeholder={t('note')} onChange={(y) => setVictims(victims.map((z, j) => (j === i ? { ...z, note: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <button onClick={() => setVictims(victims.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setVictims([...victims, { name: '', note: '' }])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { victims })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
        </div>
      </div>

      <div>
        <div className="mb-1 font-bold">{t('repairLines')}</div>
        {e.repair_lines.map((l, i) => (
          <input key={i} defaultValue={l.zh ?? ''} placeholder={t('level', { n: i + 1 })} className="mb-1 block w-full rounded border px-2 py-1"
                 onBlur={(x) => x.target.value !== (l.zh ?? '') && call(P, 'PATCH', { repair_lines: e.repair_lines.map((y, j) => (j === i ? { ...y, zh: x.target.value } : y)) })} />))}
      </div>

      {preview && <PhonePreview pages={pages} figs={figs} onClose={() => setPreview(false)} />}
    </section>
  );
}
```

### 12-4. `web/apps/admin/src/app/[locale]/figures/page.tsx`（新增）

```tsx
'use client';
// 主要人物: list, create (the server makes the id), edit the name in zh-TW / en / ja and the title, historical /
// design / reference images as JSON, full-body image and the chest-up crop; lists the events showing this person.
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';

type T = { zh?: string | null; en?: string | null; ja?: string | null };
type Fig = { id: string; name: T; title: T; full: Img | null; bust_crop: Crop | null;
             historical?: object; design?: object; reference_images?: object[];
             events?: { site: string; site_name: T; event_id: string; no: number; title: T }[] };
const LANGS = ['zh', 'en', 'ja'] as const;                           // every figure has all three names
const JSON_KEYS = ['historical', 'design', 'reference_images'] as const;   // edited as JSON text

export default function FiguresPage() {
  const t = useTranslations('era');                                  // labels
  const [rows, setRows] = useState<Fig[]>([]);                       // list
  const [cur, setCur] = useState<Fig | null>(null);                  // being edited
  const [txt, setTxt] = useState<Record<string, string>>({});        // JSON text boxes
  const [error, setError] = useState('');                            // last API error
  const [newName, setNewName] = useState<T>({});                     // new figure's names

  const load = useCallback(() => { api<Fig[]>('/figures').then(setRows).catch((e) => setError(e.message)); }, []);
  useEffect(() => { load(); }, [load]);                              // on open

  const show = (f: Fig) => {                                         // put a full row on screen
    setCur(f); setError('');
    setTxt(Object.fromEntries(JSON_KEYS.map((k) => [k, JSON.stringify(f[k], null, 2)])));   // editable text
  };
  const open = (id: string) => api<Fig>(`/figures/${id}`).then(show).catch((e) => setError(e.message));
  const patch = (d: object) => cur && api<Fig>(`/figures/${cur.id}`, { method: 'PATCH', body: JSON.stringify(d) })
    .then((f) => { show(f); load(); }).catch((e) => setError(e.message));   // save + refresh
  const create = () => api<Fig>('/figures', { method: 'POST', body: JSON.stringify({ name: newName }) })
    .then((f) => { setNewName({}); show(f); load(); }).catch((e) => setError(e.message));   // id from the server
  const saveJson = (k: (typeof JSON_KEYS)[number]) => {             // one JSON box
    try { patch({ [k]: JSON.parse(txt[k]) }); } catch { setError(t('badJson')); }   // must parse
  };

  return (
    <div className="grid gap-4 text-sm md:grid-cols-[260px_1fr]">
      <div className="space-y-2">
        <h1 className="text-lg font-bold">{t('figures')}</h1>
        {rows.map((f) => <button key={f.id} onClick={() => open(f.id)}
                                 className={`block w-full rounded px-2 py-1 text-left ${cur?.id === f.id ? 'bg-slate-800 text-white' : 'bg-white border'}`}>{f.name.zh} <span className="text-xs">{f.name.en}</span></button>)}
        <div className="space-y-1 rounded border bg-white p-2">
          {LANGS.map((l) => <input key={l} value={newName[l] ?? ''} placeholder={t(`lang.${l}`)}
                                   onChange={(e) => setNewName({ ...newName, [l]: e.target.value })} className="block w-full rounded border px-2 py-1" />)}
          <button disabled={!newName.zh} onClick={create} className="rounded bg-slate-800 px-3 py-0.5 text-white disabled:opacity-40">{t('addFigure')}</button>
        </div>
      </div>
      <div className="space-y-3">
        {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
        {cur && <>
          <div className="grid gap-2 md:grid-cols-4">
            {LANGS.map((l) => (
              <label key={l}>{t(`lang.${l}`)}
                <input key={cur.id + l} defaultValue={cur.name[l] ?? ''} onBlur={(e) => e.target.value !== (cur.name[l] ?? '') && patch({ name: { ...cur.name, [l]: e.target.value } })}
                       className="mt-1 block w-full rounded border px-2 py-1" />
              </label>))}
            <label>{t('figureTitle')}
              <input key={cur.id + 't'} defaultValue={cur.title.zh ?? ''} onBlur={(e) => patch({ title: { ...cur.title, zh: e.target.value } })} className="mt-1 block w-full rounded border px-2 py-1" />
            </label>
          </div>
          <div className="font-mono text-xs text-slate-400">id {cur.id}</div>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <div className="mb-1">{t('fullBody')}</div>
              <AssetPicker kind="figure" value={cur.full} onChange={(a) => patch({ full_asset_id: a })} />
              {cur.full && <CropBox img={cur.full} crop={cur.bust_crop} aspect={1} onSave={(c) => patch({ bust_crop: c })} />}
              <div className="mt-2 text-xs text-slate-500">{t('appearsIn')}：{cur.events?.map((e) => `${e.site_name.zh} ${e.no}. ${e.title.zh}`).join('、') || '—'}</div>
            </div>
            <div className="space-y-2">
              {JSON_KEYS.map((k) => (
                <label key={k} className="block">{t(`json.${k}`)}
                  <textarea rows={8} value={txt[k] ?? ''} onChange={(e) => setTxt({ ...txt, [k]: e.target.value })} className="mt-1 block w-full rounded border px-2 py-1 font-mono text-xs" />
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
### 12-5. `web/apps/admin/src/components/AssetPicker.tsx`（新增）

```tsx
'use client';
// Pick an image for a site / page / figure: upload a PNG or JPEG (approved at once), or paste an asset id.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';

export type Img = { id: string; status: string; width: number | null; height: number | null; url: string };

export default function AssetPicker({ kind, value, onChange }: {
  kind: 'scene' | 'figure'; value: Img | null; onChange: (assetId: string, img: Img) => void }) {
  const t = useTranslations('era');                              // labels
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

### 12-6. `web/apps/admin/src/components/CropBox.tsx`（新增）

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
  const t = useTranslations('era');                              // labels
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

### 12-7. `web/apps/admin/src/components/PhonePreview.tsx`（新增）

```tsx
'use client';
// Phone preview of an event's swipe pages as the player would see them (spec 2-4): the scene with its crop, the
// narrative, figures as their chest-up crop, and on the thief page the maid
// slot and the 派女僕・任務經費 button.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import type { Img } from './AssetPicker';
import type { Crop } from './CropBox';

type T = { zh?: string | null; en?: string | null };
type Page = { kind: 'time_place' | 'history' | 'thief'; image: Img | null; scene_crop: Crop | null; figure_ids: string[]; narrative: T };
export type Fig = { id: string; name: T; full: Img | null; bust_crop: Crop | null };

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
  const t = useTranslations('era');                                  // labels
  const [i, setI] = useState(0);                                     // current page
  const p = pages[i];                                                // shown page
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="relative w-[320px] overflow-hidden rounded-[2rem] border-8 border-black bg-black text-white"
           style={{ aspectRatio: '1290 / 2796' }} onClick={(e) => e.stopPropagation()}>
        {p?.image && <Cropped img={p.image} crop={p.scene_crop} className="absolute inset-0 w-full" />}
        <div className="absolute inset-x-0 bottom-0 space-y-2 bg-gradient-to-t from-black/90 to-transparent p-4 text-sm">
          {p?.kind === 'history' && <div className="flex gap-2">
            {p.figure_ids.map((c) => { const g = figs.find((f) => f.id === c); return g?.full
              ? <div key={c} className="w-16 text-center text-[10px]"><Cropped img={g.full} crop={g.bust_crop} className="w-16 rounded-full" />{g.name.zh}</div>
              : <div key={c} className="text-[10px]">{g?.name.zh ?? c}</div>; })}
          </div>}
          <div className="whitespace-pre-wrap">{p?.narrative.zh}</div>
          {p?.kind === 'thief' && <>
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

### 12-8. `web/apps/admin/src/i18n/locales/*.json`（修改）

每個語言檔的 `menu` 加 `sites`、`figures`，並新增 `era` 區塊。下面是 zh-TW 全文；en、ja、zh-CN 用同樣的鍵，寫檔時照翻。

```json
"menu": { "...原有鍵不動...": "", "sites": "地點與史實", "figures": "主要人物" },
"era": {
  "title": "地點與史實", "women": "女性人物候選", "eraHint": "時代只用來規劃，玩家看不到",
  "no": "#", "name": "名稱", "date": "日期", "from": "起", "to": "迄", "summary": "摘要", "events": "史實",
  "status": "狀態", "eventCount": "{live}／{n} 已上線", "isLive": "已上線", "offline": "未上線", "noSites": "這個時代還沒有地點資料",
  "loading": "讀取中…", "goLive": "上線", "goOffline": "停用", "save": "儲存", "remove": "移除", "badJson": "JSON 格式不正確，沒有儲存",
  "letter": "上一任主人的信", "clue": "過關線索", "scene": "地點場景插圖", "boss": "頭目（JSON）", "maids": "女僕名冊（JSON）",
  "thieves": "竊賊（JSON）", "battleSuits": "女僕戰鬥服（JSON）", "weaponPool": "武器（JSON）", "specialMovePool": "必殺技（JSON）", "eventTitle": "史實名稱", "altered": "被竄改後的樣子", "prefer": "偏好屬性",
  "attr": { "strength": "力量", "intelligence": "智慧", "endurance": "耐力" }, "missionCost": "任務經費", "verified": "已查證",
  "pages": "頁面（依滑動順序）", "kind": { "time_place": "時間地點", "history": "歷史", "thief": "竊賊" },
  "sceneFile": "場景檔名", "narrative": "敘述文字", "addCharacter": "＋加入人物", "addPage": "新增頁面", "savePages": "儲存頁面",
  "preview": "手機預覽", "levels": "每一級的修復金幣", "level": "第 {n} 級",
  "levelsHint": "每級要多久，看女僕偏好屬性的等級（系統設定 repair_minutes_by_grade）", "sources": "出處",
  "sourceTitle": "來源名稱", "victims": "受害者", "note": "說明", "repairLines": "修好每一級時的女僕台詞",
  "figures": "主要人物", "addFigure": "新增人物", "lang": { "zh": "中文名字", "en": "英文名字", "ja": "日文名字" }, "figureTitle": "身分", "fullBody": "全身圖（框選半身像）",
  "appearsIn": "出場的史實", "json": { "historical": "歷史資料與出處（JSON）", "design": "外觀設定（JSON）", "reference_images": "參考圖（JSON）" },
  "noImage": "還沒有圖", "notApproved": "這張圖還沒核准，上線前要先核准", "upload": "上傳圖片", "uploading": "上傳中…",
  "assetId": "或貼素材編號", "use": "使用", "wrongKind": "這張圖的種類是 {kind}，不能用在這裡", "saveCrop": "儲存裁切",
  "maidSlot": "女僕空位", "sendMaid": "派女僕・任務經費"
}
```

## 13. 驗證（寫完後我做）

1. 在用完即丟的資料庫跑 `alembic upgrade head`、`alembic downgrade 0012`，再 `upgrade head` 一次。
2. 跑 `pytest tests/test_era.py` 和全部舊測試。
3. 對用完即丟的資料庫跑 `script/seed_modules.py`：27 個時代、10 個地點、50 個史實都進去，逐一用 API 讀回，和 json 比對。
4. 在 dev 網域的後台實際操作：選時代、開愛宕山、上傳場景圖、裁切、排頁面、手機預覽、上線檢查。
5. 套到 dev 資料庫、重啟 API，要等您 OK。
