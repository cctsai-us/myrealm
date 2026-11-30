# 產圖流程 第 1 批程式碼：資料表＋目錄匯入（2026-11-26）

依據：`doc/proposal_figure_gen_files.md`（CC 11-26 OK）。照策略第七節的順序分批，這是第 1 批：
- migration 0016：**全部**新表和改動一次建好（之後幾批只寫程式，不再改表）。
- model：全部新表的類別。
- 目錄匯入：特徵選項、物品（武器、戰鬥服）、典型人物、斷紋等級、時代的人種和服裝規範，每筆發 uuid7。
- 女僕產生、斷紋成員產生、worker、Redis、後台頁面是第 2～4 批。

## 和檔案結構提案不同的地方（請確認）
1. 匯入 API 不在伺服器上讀檔：`script/seed_modules.py` 讀 json，把內容當 body 送給 `POST /admin/catalog/import`。和現在時代、地點的種子做法一樣，測試也能送自己的測試資料。
2. 重跑匯入：同一個代號只更新，不重發 id。json 裡拿掉的項目**不自動停用**，回傳 `not_in_file` 清單，由後台停用。這樣測試只動自己建的資料。
3. `game.asset` 多一個 `player_id`：玩家專屬的武器圖（player_era_weapon）要知道屬於誰，別的玩家不能看。
4. era.json 的武器、戰鬥服、人種、服裝規範現在**沒有進資料庫**（只有地點表有空的 weapon_pool 欄）。這批匯入後才有。目前只有 honnoji_1582 有內容：14 把武器、2 套戰鬥服、16 個典型人物；另外 26 個時代只有 race。

---

## 1. `backend/data/figures/rift/templates/levels.json`（新增）
內容從 traits.json 的 `level.options` 原樣搬來，`ref_image` 改名 `mask_image`；下面只列第 1 級，其他 4 級（black、crimson、fox、oni）照原值搬。
```json
{
  "_comment": "斷紋成員的五個等級（企劃書：以面具區分）與狀態定義。11-26 從 traits.json 的 level 搬來。stats：每項在範圍內抽整數；weight：出現機率（%）。mask_image：figures/rift/masks/ 底下的面具原稿檔名，還沒有的寫 null。",
  "version": 1,
  "levels": [
    {"id": "blank", "rank": 1, "zh": "白面", "en_name": "Blank Mask",
     "en": "angular white full-face mask with sharp faceted cheek and nose planes, upward-slanted narrow eye slits with a faint blue glow inside, a thin gold crack running from the forehead down through the right eye, a thin straight mouth line",
     "stats": {"strength": [10, 30], "wisdom": [10, 30], "endurance": [10, 30], "stamina": [10, 30]},
     "weight": 70, "mask_image": "old_mask_ref.png"}
  ],
  "statuses": [
    {"id": "pending", "zh": "待產圖"},
    {"id": "generated", "zh": "已產圖"},
    {"id": "approved", "zh": "已核准"},
    {"id": "rejected", "zh": "退回"},
    {"id": "disabled", "zh": "停用"}
  ]
}
```

## 2. `backend/data/figures/rift/templates/traits.json`（修改）
- 刪掉整個 `"level": {...}`（已搬到 levels.json）。
- `"version": 11` 改成 `12`。

---

## 3. `backend/migrations/versions/0016_figure_gen.py`（新增）
```python
"""Figure generation (proposal_figure_gen v2 + files, CC 2026-11-26): catalog tables with uuid7 for every trait
option, item, archetype and rift level; rift members; per-era weapons (a player's maid / a rift member) with their
two pictures; render jobs; maid kinds and status; era race / dress code; asset links. Seeded through the admin API.

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-26
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0015

revision: str = "0016"                                               # this migration
down_revision: Union[str, None] = "0015"                             # after the S3 columns
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

TS = """created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms()"""         # unix ms, as every table
STATUS = "'pending', 'generated', 'approved', 'rejected', 'disabled'"   # levels.json statuses
NO_ERA = "'00000000-0000-0000-0000-000000000000'::uuid"              # stands for "no era" inside unique indexes
ART = """hold_asset_id uuid,                                          -- standing, holding the weapon
          hold_url text,                                             -- /api/v1/assets/<hold_asset_id>
          fight_asset_id uuid,                                       -- fighting pose with the weapon
          fight_url text,                                            -- /api/v1/assets/<fight_asset_id>
          status text NOT NULL DEFAULT 'pending'"""                  # pending until both pictures exist


def upgrade() -> None:
    op.execute("""
        CREATE TABLE game.trait_option (
          id uuid NOT NULL,                                          -- uuid7 from the app
          scope text NOT NULL,                                       -- maid / rift
          era_id uuid,                                               -- NULL: default template; else this era's own word
          key text NOT NULL,                                         -- hair_color, figure, hairstyle ...
          code text NOT NULL,                                        -- json id: jet_black
          name jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- {zh}
          en text NOT NULL DEFAULT '',                               -- prompt words
          data jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- the rest of the json entry: cm, years, hex, gender ...
          weight double precision NOT NULL DEFAULT 1,                -- draw weight
          active boolean NOT NULL DEFAULT true,                      -- false: never drawn
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_trait_option PRIMARY KEY (id),
          CONSTRAINT ck_trait_option_scope CHECK (scope IN ('maid', 'rift')),
          CONSTRAINT fk_trait_option_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT
        )""")
    op.execute(f"CREATE UNIQUE INDEX uq_trait_option_code ON game.trait_option "
               f"(scope, COALESCE(era_id, {NO_ERA}), key, code)")    # one row per code, re-import updates it
    op.execute("""
        CREATE TABLE game.item (
          id uuid NOT NULL,
          kind text NOT NULL,                                        -- weapon / battle_suit
          era_id uuid,                                               -- NULL: any era
          code text NOT NULL,                                        -- json id: honnoji_1582.yari
          name jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- {zh}
          en text NOT NULL DEFAULT '',                               -- prompt words
          stat text,                                                 -- strength / intelligence / endurance (weapons)
          bonus jsonb,                                               -- stat bonus, NULL until designed
          users text[] NOT NULL DEFAULT '{}',                        -- maid / bandit
          weight double precision NOT NULL DEFAULT 1,                -- draw weight
          data jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- the rest of the json entry
          active boolean NOT NULL DEFAULT true,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_item PRIMARY KEY (id),
          CONSTRAINT uq_item_kind_code UNIQUE (kind, code),
          CONSTRAINT ck_item_kind CHECK (kind IN ('weapon', 'battle_suit')),
          CONSTRAINT ck_item_users CHECK (users <@ ARRAY['maid', 'bandit']),
          CONSTRAINT fk_item_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT
        )""")
    op.execute("""
        CREATE TABLE game.archetype (
          id uuid NOT NULL,
          era_id uuid NOT NULL,                                      -- archetypes belong to an era
          scope text NOT NULL,                                       -- rift (maid later)
          code text NOT NULL,                                        -- merchant
          name jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- {zh}
          weight double precision NOT NULL DEFAULT 1,
          allow jsonb NOT NULL DEFAULT '{}'::jsonb,                  -- key -> [trait_option uuid] it may draw
          bias jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- key -> {trait_option uuid: weight factor}
          data jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- age range, clothes text ...
          active boolean NOT NULL DEFAULT true,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_archetype PRIMARY KEY (id),
          CONSTRAINT uq_archetype_era_id_scope_code UNIQUE (era_id, scope, code),
          CONSTRAINT ck_archetype_scope CHECK (scope IN ('maid', 'rift')),
          CONSTRAINT fk_archetype_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT
        )""")
    op.execute("""
        CREATE TABLE game.rift_level (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- blank, black, crimson, fox, oni
          rank integer NOT NULL,                                     -- 1..5
          name jsonb NOT NULL DEFAULT '{}'::jsonb,                   -- {zh, en}
          mask_prompt text NOT NULL,                                 -- the mask's prompt words
          mask_image text,                                           -- file name under figures/rift/masks/
          mask_asset_id uuid,                                        -- the approved mask picture
          stats jsonb NOT NULL DEFAULT '{}'::jsonb,                  -- stat -> [min, max]
          weight double precision NOT NULL DEFAULT 1,                -- appearance chance (%)
          active boolean NOT NULL DEFAULT true,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_rift_level PRIMARY KEY (id),
          CONSTRAINT uq_rift_level_code UNIQUE (code),
          CONSTRAINT uq_rift_level_rank UNIQUE (rank),
          CONSTRAINT fk_rift_level_mask_asset_id_asset FOREIGN KEY (mask_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute(f"""
        CREATE TABLE game.rift_member (
          id uuid NOT NULL,
          era_id uuid,                                               -- NULL: made from the default template
          level_id uuid NOT NULL,                                    -- decides the mask
          archetype_id uuid,                                         -- NULL: no archetype
          traits jsonb NOT NULL DEFAULT '{{}}'::jsonb,               -- key -> trait_option uuid
          stats jsonb NOT NULL DEFAULT '{{}}'::jsonb,                -- stat -> value drawn in the level's range
          prompt text,                                               -- the person prompt
          negative text,                                             -- incl. the era's dress code negative
          seed bigint,
          status text NOT NULL DEFAULT 'pending',
          unmasked_asset_id uuid,                                    -- step 1: the person without the mask
          unmasked_url text,
          image_asset_id uuid,                                       -- step 2: wearing the level's mask
          image_url text,
          {TS},
          CONSTRAINT pk_rift_member PRIMARY KEY (id),
          CONSTRAINT ck_rift_member_status CHECK (status IN ({STATUS})),
          CONSTRAINT fk_rift_member_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT,
          CONSTRAINT fk_rift_member_level_id_rift_level FOREIGN KEY (level_id) REFERENCES game.rift_level (id) ON DELETE RESTRICT,
          CONSTRAINT fk_rift_member_archetype_id_archetype FOREIGN KEY (archetype_id) REFERENCES game.archetype (id) ON DELETE RESTRICT,
          CONSTRAINT fk_rift_member_unmasked_asset_id_asset FOREIGN KEY (unmasked_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL,
          CONSTRAINT fk_rift_member_image_asset_id_asset FOREIGN KEY (image_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("CREATE INDEX ix_rift_member_level_id_status ON game.rift_member (level_id, status)")   # list by level
    op.execute(f"""
        CREATE TABLE game.rift_era_weapon (
          id uuid NOT NULL,
          rift_member_id uuid NOT NULL,
          era_id uuid NOT NULL,                                      -- one weapon per member per era
          item_id uuid NOT NULL,                                     -- weapon with users containing bandit
          {ART},
          {TS},
          CONSTRAINT pk_rift_era_weapon PRIMARY KEY (id),
          CONSTRAINT uq_rift_era_weapon_rift_member_id_era_id UNIQUE (rift_member_id, era_id),
          CONSTRAINT ck_rift_era_weapon_status CHECK (status IN ({STATUS})),
          CONSTRAINT fk_rift_era_weapon_rift_member_id_rift_member FOREIGN KEY (rift_member_id) REFERENCES game.rift_member (id) ON DELETE CASCADE,
          CONSTRAINT fk_rift_era_weapon_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT,
          CONSTRAINT fk_rift_era_weapon_item_id_item FOREIGN KEY (item_id) REFERENCES game.item (id) ON DELETE RESTRICT,
          CONSTRAINT fk_rift_era_weapon_hold_asset_id_asset FOREIGN KEY (hold_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL,
          CONSTRAINT fk_rift_era_weapon_fight_asset_id_asset FOREIGN KEY (fight_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute(f"""
        CREATE TABLE game.player_era_weapon (
          id uuid NOT NULL,
          player_id uuid NOT NULL,                                   -- only this player sees / uses it
          player_maid_id uuid NOT NULL,
          era_id uuid NOT NULL,                                      -- one weapon per maid per era (any site, any event)
          item_id uuid NOT NULL,                                     -- weapon with users containing maid
          {ART},
          {TS},
          CONSTRAINT pk_player_era_weapon PRIMARY KEY (id),
          CONSTRAINT uq_player_era_weapon_player_maid_id_era_id UNIQUE (player_maid_id, era_id),
          CONSTRAINT ck_player_era_weapon_status CHECK (status IN ({STATUS})),
          CONSTRAINT fk_player_era_weapon_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_player_era_weapon_player_maid_id_player_maid FOREIGN KEY (player_maid_id) REFERENCES game.player_maid (id) ON DELETE CASCADE,
          CONSTRAINT fk_player_era_weapon_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT,
          CONSTRAINT fk_player_era_weapon_item_id_item FOREIGN KEY (item_id) REFERENCES game.item (id) ON DELETE RESTRICT,
          CONSTRAINT fk_player_era_weapon_hold_asset_id_asset FOREIGN KEY (hold_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL,
          CONSTRAINT fk_player_era_weapon_fight_asset_id_asset FOREIGN KEY (fight_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("CREATE INDEX ix_player_era_weapon_player_id_era_id ON game.player_era_weapon (player_id, era_id)")
    op.execute(f"""
        CREATE TABLE game.render_job (
          id uuid NOT NULL,
          kind text NOT NULL,                                        -- see ck_render_job_kind
          maid_id uuid,                                              -- one of the four owners
          rift_member_id uuid,
          player_era_weapon_id uuid,
          rift_era_weapon_id uuid,
          inputs jsonb NOT NULL DEFAULT '{{}}'::jsonb,               -- uuid of everything in the picture
          prompt text,
          negative text,
          seed bigint,
          workflow jsonb,                                            -- the graphs sent to gpu_mgmt
          gpu_job_ids jsonb NOT NULL DEFAULT '[]'::jsonb,            -- one per step (edit, 2.5D pass ...)
          status text NOT NULL DEFAULT 'queued',                     -- queued / running / done / failed
          error text,                                                -- exception type only
          asset_id uuid,                                             -- the result
          {TS},
          CONSTRAINT pk_render_job PRIMARY KEY (id),
          CONSTRAINT ck_render_job_kind CHECK (kind IN ('new_maid', 'commoner', 'famous', 'rift_unmasked', 'rift_mask',
            'weapon_hold', 'battle_pose', 'outfit_text', 'outfit_upload', 'pose')),
          CONSTRAINT ck_render_job_status CHECK (status IN ('queued', 'running', 'done', 'failed')),
          CONSTRAINT ck_render_job_owner CHECK (num_nonnulls(maid_id, rift_member_id, player_era_weapon_id, rift_era_weapon_id) = 1),
          CONSTRAINT fk_render_job_maid_id_maid FOREIGN KEY (maid_id) REFERENCES game.maid (id) ON DELETE CASCADE,
          CONSTRAINT fk_render_job_rift_member_id_rift_member FOREIGN KEY (rift_member_id) REFERENCES game.rift_member (id) ON DELETE CASCADE,
          CONSTRAINT fk_render_job_player_era_weapon_id_player_era_weapon FOREIGN KEY (player_era_weapon_id) REFERENCES game.player_era_weapon (id) ON DELETE CASCADE,
          CONSTRAINT fk_render_job_rift_era_weapon_id_rift_era_weapon FOREIGN KEY (rift_era_weapon_id) REFERENCES game.rift_era_weapon (id) ON DELETE CASCADE,
          CONSTRAINT fk_render_job_asset_id_asset FOREIGN KEY (asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        )""")
    op.execute("CREATE INDEX ix_render_job_status_created_at ON game.render_job (status, created_at)")   # the job list
    op.execute(f"""
        ALTER TABLE game.maid
          ADD COLUMN kind text NOT NULL DEFAULT 'persona',           -- persona / commoner / famous
          ADD COLUMN era_id uuid,                                    -- commoner / famous: their era
          ADD COLUMN famous_code text,                               -- famous: era.json maids.famous[].id
          ADD COLUMN status text NOT NULL DEFAULT 'pending',
          ADD COLUMN image_asset_id uuid,                            -- her full-body picture
          ADD COLUMN image_url text,
          ALTER COLUMN archetype DROP NOT NULL,                      -- commoner / famous: no persona
          ALTER COLUMN personas_version DROP NOT NULL,
          ALTER COLUMN personality DROP NOT NULL,
          ADD CONSTRAINT ck_maid_kind CHECK (kind IN ('persona', 'commoner', 'famous')),
          ADD CONSTRAINT ck_maid_status CHECK (status IN ({STATUS})),
          ADD CONSTRAINT ck_maid_persona CHECK (kind <> 'persona'
            OR (archetype IS NOT NULL AND personas_version IS NOT NULL AND personality IS NOT NULL)),
          ADD CONSTRAINT ck_maid_famous CHECK ((kind = 'famous') = (famous_code IS NOT NULL)),
          ADD CONSTRAINT ck_maid_era CHECK (kind <> 'famous' OR era_id IS NOT NULL),   -- famous: always an era
          ADD CONSTRAINT fk_maid_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT,
          ADD CONSTRAINT fk_maid_image_asset_id_asset FOREIGN KEY (image_asset_id) REFERENCES game.asset (id) ON DELETE SET NULL
        """)
    op.execute("""
        UPDATE game.maid m SET image_asset_id = a.id, image_url = '/api/v1/assets/' || a.id,
                               status = CASE a.status WHEN 'approved' THEN 'approved' ELSE 'generated' END
          FROM (SELECT DISTINCT ON (maid_id) id, maid_id, status FROM game.asset
                 WHERE kind = 'full_body' AND maid_id IS NOT NULL
                 ORDER BY maid_id, (status = 'approved') DESC, created_at DESC) a
         WHERE a.maid_id = m.id
        """)                                                         # existing maids: newest picture, approved first
    op.execute("""
        ALTER TABLE game.era
          ADD COLUMN race jsonb NOT NULL DEFAULT '{}'::jsonb,        -- {region, negative, allow: {maid|rift: {key: [uuid]}}}
          ADD COLUMN dress_code jsonb NOT NULL DEFAULT '{}'::jsonb   -- era.json dress_code as is (rule, forbidden, negative)
        """)
    op.execute("""
        ALTER TABLE game.asset
          ADD COLUMN render_job_id uuid,                             -- the job that made it
          ADD COLUMN rift_member_id uuid,                            -- owner: a rift member
          ADD COLUMN player_id uuid,                                 -- owner: one player only (era weapon pictures)
          ADD COLUMN ids jsonb NOT NULL DEFAULT '{}'::jsonb,         -- the same-name .json: every uuid in the picture
          ADD CONSTRAINT fk_asset_render_job_id_render_job FOREIGN KEY (render_job_id) REFERENCES game.render_job (id) ON DELETE SET NULL,
          ADD CONSTRAINT fk_asset_rift_member_id_rift_member FOREIGN KEY (rift_member_id) REFERENCES game.rift_member (id) ON DELETE SET NULL,
          ADD CONSTRAINT fk_asset_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE SET NULL
        """)
    op.execute("CREATE INDEX ix_asset_rift_member_id ON game.asset (rift_member_id)")   # a member's pictures
    op.execute("CREATE INDEX ix_asset_player_id ON game.asset (player_id)")             # a player's pictures
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # new kinds
    op.execute("""ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN
                  ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure',
                   'mask', 'rift_unmasked', 'rift_member', 'weapon_hold', 'battle_pose', 'pose'))""")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # + the new owners
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ('scene', 'figure', 'mask') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL
              AND rift_member_id IS NULL)
          OR (kind IN ('rift_unmasked', 'rift_member') AND rift_member_id IS NOT NULL AND maid_id IS NULL
              AND mansion_id IS NULL AND player_id IS NULL)
          OR (kind IN ('weapon_hold', 'battle_pose') AND mansion_id IS NULL
              AND ((maid_id IS NOT NULL AND player_id IS NOT NULL) OR rift_member_id IS NOT NULL))
          OR (kind = 'pose' AND maid_id IS NOT NULL AND mansion_id IS NULL))
        """)


def downgrade() -> None:
    op.execute("DELETE FROM game.asset WHERE kind IN ('mask', 'rift_unmasked', 'rift_member', 'weapon_hold', "
               "'battle_pose', 'pose') AND status <> 'approved'")   # guard keeps approved: downgrade then fails, on purpose
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # back to 0013's
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL)
          OR (kind IN ('scene', 'figure') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL))
        """)
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")
    op.execute("""ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN
                  ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure'))""")
    op.execute("ALTER TABLE game.asset DROP COLUMN ids, DROP COLUMN player_id, DROP COLUMN rift_member_id, "
               "DROP COLUMN render_job_id")                          # FKs and indexes go with the columns
    op.execute("ALTER TABLE game.era DROP COLUMN dress_code, DROP COLUMN race")
    op.execute("DELETE FROM game.maid WHERE kind <> 'persona'")      # they cannot satisfy the old NOT NULLs
    op.execute("""
        ALTER TABLE game.maid
          DROP CONSTRAINT ck_maid_era, DROP CONSTRAINT ck_maid_famous, DROP CONSTRAINT ck_maid_persona,
          DROP CONSTRAINT ck_maid_status, DROP CONSTRAINT ck_maid_kind,
          ALTER COLUMN personality SET NOT NULL, ALTER COLUMN personas_version SET NOT NULL,
          ALTER COLUMN archetype SET NOT NULL,
          DROP COLUMN image_url, DROP COLUMN image_asset_id, DROP COLUMN status, DROP COLUMN famous_code,
          DROP COLUMN era_id, DROP COLUMN kind
        """)
    for t in ("render_job", "player_era_weapon", "rift_era_weapon", "rift_member", "rift_level", "archetype",
              "item", "trait_option"):                               # children first
        op.execute(f"DROP TABLE game.{t}")                           # one table at a time
```
註：`ck_maid_era`：百姓可以沒有時代（用預設範本），名人一定有時代。

---

## 4. `backend/model/figure.py`（新增）
```python
"""Figure generation tables (0016): catalog (trait options, items, archetypes, rift levels), rift members, per-era
weapons with their two pictures, render jobs; FigureRepo: every DB read and write of them."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB / nullable columns

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, Text, func, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID        # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here
J = lambda d: sql_text(f"'{d}'::jsonb")                              # noqa: E731 - JSONB server default
TRUE = sql_text("true")                                              # boolean server default
PENDING = sql_text("'pending'")                                      # status server default
ASSET_FK = "game.asset.id"                                           # pictures


class TraitOption(IdMixin, AuditMixin, Base):
    __tablename__ = "trait_option"                                   # one option of one trait
    __table_args__ = {"schema": SCHEMA}                              # unique index uq_trait_option_code is in 0016
    scope: Mapped[str] = mapped_column(Text, nullable=False)         # maid / rift
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: default
    key: Mapped[str] = mapped_column(Text, nullable=False)           # hair_color
    code: Mapped[str] = mapped_column(Text, nullable=False)          # jet_black
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # prompt words
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # cm, years, hex ...
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class Item(IdMixin, AuditMixin, Base):
    __tablename__ = "item"                                           # weapons, battle suits
    __table_args__ = {"schema": SCHEMA}                              # game.item
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # weapon / battle_suit
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: any era
    code: Mapped[str] = mapped_column(Text, nullable=False)          # honnoji_1582.yari
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # prompt words
    stat: Mapped[Optional[str]] = mapped_column(Text)                # strength ...
    bonus: Mapped[Optional[Any]] = mapped_column(JSONB)              # NULL until designed
    users: Mapped[list] = mapped_column(ARRAY(Text), nullable=False, server_default=sql_text("'{}'"))   # maid / bandit
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # rest of the entry
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class Archetype(IdMixin, AuditMixin, Base):
    __tablename__ = "archetype"                                      # 典型人物 of an era
    __table_args__ = {"schema": SCHEMA}                              # game.archetype
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)         # rift
    code: Mapped[str] = mapped_column(Text, nullable=False)          # merchant
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    allow: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> [option uuid]
    bias: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> {option uuid: factor}
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # age, clothes ...
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class RiftLevel(IdMixin, AuditMixin, Base):
    __tablename__ = "rift_level"                                     # 5 levels = 5 masks
    __table_args__ = {"schema": SCHEMA}                              # game.rift_level
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # blank
    rank: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)   # 1..5
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh, en}
    mask_prompt: Mapped[str] = mapped_column(Text, nullable=False)   # mask words
    mask_image: Mapped[Optional[str]] = mapped_column(Text)          # file under figures/rift/masks/
    mask_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # approved mask
    stats: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # stat -> [min, max]
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # chance (%)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class RiftMember(IdMixin, AuditMixin, Base):
    __tablename__ = "rift_member"                                    # 斷紋成員
    __table_args__ = {"schema": SCHEMA}                              # game.rift_member
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: default
    level_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_level.id", ondelete="RESTRICT"), nullable=False)
    archetype_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.archetype.id", ondelete="RESTRICT"))
    traits: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> option uuid
    stats: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # stat -> value
    prompt: Mapped[Optional[str]] = mapped_column(Text)              # person prompt
    negative: Mapped[Optional[str]] = mapped_column(Text)            # + dress code negative
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)          # step 1 seed
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=PENDING)   # levels.json statuses
    unmasked_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # step 1
    unmasked_url: Mapped[Optional[str]] = mapped_column(Text)        # /api/v1/assets/<id>
    image_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # step 2 (mask)
    image_url: Mapped[Optional[str]] = mapped_column(Text)           # /api/v1/assets/<id>


class _EraWeaponArt:
    """The two pictures of one weapon in one era (shared by the player and rift tables)."""
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.item.id", ondelete="RESTRICT"), nullable=False)
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    hold_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # standing
    hold_url: Mapped[Optional[str]] = mapped_column(Text)            # its URL
    fight_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # fighting
    fight_url: Mapped[Optional[str]] = mapped_column(Text)           # its URL
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=PENDING)   # both pictures -> generated


class RiftEraWeapon(IdMixin, AuditMixin, _EraWeaponArt, Base):
    __tablename__ = "rift_era_weapon"                                # a member's weapon in one era
    __table_args__ = {"schema": SCHEMA}                              # unique (rift_member_id, era_id)
    rift_member_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="CASCADE"), nullable=False)


class PlayerEraWeapon(IdMixin, AuditMixin, _EraWeaponArt, Base):
    __tablename__ = "player_era_weapon"                              # a player's maid's weapon in one era
    __table_args__ = {"schema": SCHEMA}                              # unique (player_maid_id, era_id)
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"), nullable=False)
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_maid.id", ondelete="CASCADE"), nullable=False)


class RenderJob(IdMixin, AuditMixin, Base):
    __tablename__ = "render_job"                                     # one picture = one job
    __table_args__ = {"schema": SCHEMA}                              # game.render_job
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # new_maid, rift_mask, battle_pose ...
    maid_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="CASCADE"))   # owner (one of 4)
    rift_member_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="CASCADE"))
    player_era_weapon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_era_weapon.id", ondelete="CASCADE"))
    rift_era_weapon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_era_weapon.id", ondelete="CASCADE"))
    inputs: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # every uuid in the picture
    prompt: Mapped[Optional[str]] = mapped_column(Text)              # positive
    negative: Mapped[Optional[str]] = mapped_column(Text)            # negative
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)          # first step's seed
    workflow: Mapped[Optional[Any]] = mapped_column(JSONB)           # graphs sent
    gpu_job_ids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # per step
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'queued'"))   # queued ...
    error: Mapped[Optional[str]] = mapped_column(Text)               # exception type only
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # result


class FigureRepo:
    """Every read and write of the 0016 tables. The catalog import writes many rows and commits once."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def option(self, scope: str, era_id: Optional[uuid.UUID], key: str, code: str) -> Optional[TraitOption]:
        q = select(TraitOption).where(TraitOption.scope == scope, TraitOption.key == key, TraitOption.code == code,
                                      TraitOption.era_id.is_(None) if era_id is None else TraitOption.era_id == era_id)
        return self.db.scalars(q).first()                            # None when missing

    def options(self, scope: str, era_id: Optional[uuid.UUID], keys: list[str]) -> list[TraitOption]:
        """Every option of these keys in one group (default template or one era), for not_in_file."""
        q = select(TraitOption).where(TraitOption.scope == scope, TraitOption.key.in_(keys),
                                      TraitOption.era_id.is_(None) if era_id is None else TraitOption.era_id == era_id)
        return list(self.db.scalars(q))                              # rows

    def item(self, kind: str, code: str) -> Optional[Item]:
        return self.db.scalars(select(Item).where(Item.kind == kind, Item.code == code)).first()   # None when missing

    def items(self, era_id: uuid.UUID) -> list[Item]:
        return list(self.db.scalars(select(Item).where(Item.era_id == era_id)))   # one era's items

    def archetype(self, era_id: uuid.UUID, scope: str, code: str) -> Optional[Archetype]:
        return self.db.scalars(select(Archetype).where(Archetype.era_id == era_id, Archetype.scope == scope,
                                                       Archetype.code == code)).first()   # None when missing

    def archetypes(self, era_id: uuid.UUID, scope: str) -> list[Archetype]:
        return list(self.db.scalars(select(Archetype).where(Archetype.era_id == era_id, Archetype.scope == scope)))

    def level(self, code: str) -> Optional[RiftLevel]:
        return self.db.scalars(select(RiftLevel).where(RiftLevel.code == code)).first()   # None when missing

    def levels(self) -> list[RiftLevel]:
        return list(self.db.scalars(select(RiftLevel).order_by(RiftLevel.rank)))   # 1..5

    def counts(self) -> dict:
        """Rows per catalog table (the import's answer)."""
        return {t.__tablename__: self.db.scalar(select(func.count()).select_from(t))   # one count per table
                for t in (TraitOption, Item, Archetype, RiftLevel)}

    def add(self, row) -> None:
        self.db.add(row)                                             # new row, committed with the rest

    def flush(self) -> None:
        self.db.flush()                                              # ids visible to later lookups, no commit

    def commit(self) -> None:
        self.db.commit()                                             # the whole import at once

    def rollback(self) -> None:
        self.db.rollback()                                           # nothing of the import stays
```

## 5. `backend/model/era.py`（修改：Era 加兩欄）
```python
    race: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {region, negative, allow: {maid|rift: {key: [uuid]}}} (0016)
    dress_code: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # era.json dress_code as is (0016)
```

## 6. `backend/model/maid.py`（修改：Maid 加欄位，三欄改可空）
```python
    archetype: Mapped[Optional[str]] = mapped_column(Text)            # persona only (0016: nullable)
    personas_version: Mapped[Optional[int]] = mapped_column(Integer)  # persona only (0016: nullable)
    personality: Mapped[Optional[Any]] = mapped_column(JSONB)        # persona only (0016: nullable)
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'persona'"))   # persona / commoner / famous
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # her era
    famous_code: Mapped[Optional[str]] = mapped_column(Text)          # era.json maids.famous[].id
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))   # levels.json statuses
    image_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body
    image_url: Mapped[Optional[str]] = mapped_column(Text)            # /api/v1/assets/<id>
```
`helper/maid_files.py` 的 COLUMNS 加上 `kind, era_id, famous_code, status, image_asset_id, image_url`（maid.json 是 DB 列的完整副本）。

## 7. `backend/model/asset.py`（修改：Asset 加四欄）
```python
    render_job_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.render_job.id", ondelete="SET NULL"))   # made by (0016)
    rift_member_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="SET NULL"))   # owner (0016)
    player_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="SET NULL"))   # only this player (0016)
    ids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # every uuid in the picture (0016)
```

---

## 8. `backend/controller/catalog.py`（新增）
```python
"""Catalog import (proposal_figure_gen v2, CC 2026-11-26): trait options, items, archetypes, rift levels and each
era's race / dress code, from the json bodies the seed sends. Every row gets a uuid7 once; a re-import updates by
code and never issues a new id. Codes in archetypes and race are turned into trait_option uuids. One transaction:
an unknown code fails the whole import. Rows missing from the files are listed, never switched off here."""
from __future__ import annotations                                   # type hints as text

from uuid_utils.compat import uuid7                                  # time-ordered ids

from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Era, EraRepo                                   # eras by code
from model.figure import Archetype, FigureRepo, Item, RiftLevel, TraitOption   # rows + repo; no sqlalchemy here

OPTION_KEYS = ("id", "zh", "en", "weight")                           # option fields with their own column
ITEM_KEYS = ("id", "zh", "en", "weight", "stat", "bonus", "users", "for")   # item fields with their own column
ARCH_LISTS = ("gender", "figure", "color", "hairstyle", "headwear", "carry", "footwear")   # archetype lists of codes


def _upsert_option(repo: FigureRepo, scope: str, era_id, key: str, o: dict, seen: dict) -> TraitOption:
    """One option row by (scope, era, key, code): new uuid7 the first time, updated after."""
    row = repo.option(scope, era_id, key, o["id"])                   # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or TraitOption(id=uuid7(), scope=scope, era_id=era_id, key=key, code=o["id"])   # first time: new id
    row.name = {"zh": o.get("zh", "")}                               # display name
    row.en = o.get("en", "")                                         # prompt words
    row.weight = float(o.get("weight", 1))                           # draw weight
    row.data = {k: v for k, v in o.items() if k not in OPTION_KEYS}  # cm, years, hex, gender, allow ...
    repo.add(row)                                                    # new or changed
    return row                                                       # for the code -> uuid map


def _group(repo: FigureRepo, scope: str, era_id, groups: dict, seen: dict, missing: list, where: str) -> dict:
    """All options of {key: [option]} in one group; returns {key: {code: uuid}}; lists DB rows not in the file."""
    out = {key: {o["id"]: _upsert_option(repo, scope, era_id, key, o, seen).id for o in opts}   # code -> uuid
           for key, opts in groups.items()}                         # every key in the file
    for row in repo.options(scope, era_id, list(groups)):            # what the DB has for these keys
        if row.code not in out[row.key]:                             # dropped from the file
            missing.append(f"{where}.{row.key}.{row.code}")          # admin decides
    return out                                                       # {key: {code: uuid}}


def _ids(codes, table: dict, where: str, unknown: list) -> list[str]:
    """Codes -> uuid text through one key's table; unknown codes go to the error list."""
    out = []                                                         # uuids in order
    for c in codes:                                                  # each code
        if c in table:                                               # known
            out.append(str(table[c]))                                # as text in JSONB
        else:
            unknown.append(f"{where}:{c}")                           # reported, import fails
    return out                                                       # resolved ones


def _item(repo: FigureRepo, kind: str, era_id, w: dict, seen: dict) -> Item:
    """One weapon / battle suit by (kind, code)."""
    row = repo.item(kind, w["id"])                                   # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or Item(id=uuid7(), kind=kind, code=w["id"])           # first time: new id
    row.era_id = era_id                                              # its era
    row.name = {"zh": w.get("zh", "")}                               # display name
    row.en = w.get("en", "")                                         # prompt words
    row.stat = w.get("stat")                                         # weapons only
    row.bonus = w.get("bonus")                                       # NULL until designed
    row.users = w.get("users") or ([w["for"]] if w.get("for") else [])   # battle suits say "for": "maid"
    row.weight = float(w.get("weight", 1))                           # draw weight
    row.data = {k: v for k, v in w.items() if k not in ITEM_KEYS}    # key ...
    repo.add(row)                                                    # new or changed
    return row                                                       # done


def _archetype(repo: FigureRepo, era: Era, a: dict, tables: dict, seen: dict, unknown: list) -> Archetype:
    """One rift archetype; its code lists become option uuids (era words first, then the default template)."""
    row = repo.archetype(era.id, "rift", a["id"])                    # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or Archetype(id=uuid7(), era_id=era.id, scope="rift", code=a["id"])   # first time: new id
    row.name = {"zh": a.get("zh", "")}                               # display name
    row.weight = float(a.get("weight", 1))                           # draw weight
    row.allow = {k: _ids(a[k], tables.get(k, {}), f"{era.code}.{a['id']}.{k}", unknown)   # codes -> uuids
                 for k in ARCH_LISTS if k in a}                      # only the lists it has
    row.bias = {k: {str(tables[k][c]): f for c, f in v.items() if c in tables.get(k, {})}   # skin_bias -> skin
                for k, v in (("skin", a.get("skin_bias") or {}),)}   # the only bias in the files today
    bad = [c for c in (a.get("skin_bias") or {}) if c not in tables.get("skin", {})]   # unknown bias codes
    unknown.extend(f"{era.code}.{a['id']}.skin_bias:{c}" for c in bad)   # reported
    row.data = {k: v for k, v in a.items() if k not in ARCH_LISTS + ("id", "zh", "weight", "skin_bias")}   # age, clothes
    repo.add(row)                                                    # new or changed
    return row                                                       # done


def _race(race: dict, tables: dict, unknown: list, era_code: str) -> dict:
    """era.json race with allow codes turned into uuids for both scopes (maid and rift trait tables)."""
    allow = {}                                                       # scope -> key -> [uuid]
    for scope in ("maid", "rift"):                                   # commoner maids and rift members
        allow[scope] = {}                                            # this scope's keys
        for key, codes in (race.get("allow") or {}).items():         # skin, hair_color, eye_color
            known = tables[scope].get(key, {})                       # this scope's codes for the key
            allow[scope][key] = [str(known[c]) for c in codes if c in known]   # resolved
            if scope == "rift":                                      # race codes are rift codes (era.json comment)
                unknown.extend(f"{era_code}.race.{key}:{c}" for c in codes if c not in known)   # must exist
    return {"region": race.get("region"), "negative": race.get("negative", ""), "allow": allow}   # stored


def import_all(db, body: dict) -> dict:
    """POST /admin/catalog/import. body: maid_traits (templates/maid/traits.json), rift_traits
    (figures/rift/templates/traits.json), levels (levels.json), eras ([era.json]); each part optional."""
    repo, eras = FigureRepo(db), EraRepo(db)                         # DB access
    seen = {"new": 0, "updated": 0}                                  # report
    missing: list[str] = []                                          # in the DB, not in the file
    unknown: list[str] = []                                          # codes that point nowhere
    tables = {"maid": {}, "rift": {}}                                # scope -> key -> code -> uuid (defaults)
    try:
        if body.get("maid_traits"):                                  # default maid template
            tables["maid"] = _group(repo, "maid", None, body["maid_traits"]["attributes"], seen, missing, "maid")
        if body.get("rift_traits"):                                  # default rift template
            tables["rift"] = _group(repo, "rift", None, body["rift_traits"]["person"], seen, missing, "rift")
        repo.flush()                                                 # ids visible below
        for lv in (body.get("levels") or {}).get("levels", []):      # 5 levels
            row = repo.level(lv["id"])                               # existing?
            seen["new" if row is None else "updated"] += 1           # report
            row = row or RiftLevel(id=uuid7(), code=lv["id"], rank=lv["rank"], mask_prompt=lv["en"])   # new id
            row.rank, row.mask_prompt = lv["rank"], lv["en"]         # order, mask words
            row.name = {"zh": lv.get("zh", ""), "en": lv.get("en_name", "")}   # names
            row.mask_image, row.stats = lv.get("mask_image"), lv.get("stats") or {}   # file, ranges
            row.weight = float(lv.get("weight", 1))                  # chance (%)
            repo.add(row)                                            # new or changed
        for ej in body.get("eras") or []:                            # each era.json
            era = eras.by_code(Era, ej["id"])                        # seeded by PUT /eras first
            if era is None:                                          # unknown era
                unknown.append(f"era:{ej['id']}")                    # reported
                continue                                             # next era
            pool = (ej.get("thieves") or {}).get("outfit_pool") or {}   # era words for rift members
            era_tables = _group(repo, "rift", era.id, pool, seen, missing, ej["id"])   # code -> uuid
            repo.flush()                                             # ids visible below
            lookup = {**tables["rift"], **era_tables}                # era words first, then default
            for kind, src in (("weapon", ej.get("weapon_pool")), ("battle_suit", ej.get("battle_suits"))):
                codes = {_item(repo, kind, era.id, w, seen).code for w in src or []}   # upsert each
                missing.extend(f"{ej['id']}.{kind}.{i.code}" for i in repo.items(era.id)
                               if i.kind == kind and i.code not in codes)   # dropped from the file
            arch = {_archetype(repo, era, a, lookup, seen, unknown).code   # upsert each
                    for a in (ej.get("thieves") or {}).get("archetypes") or []}
            missing.extend(f"{ej['id']}.archetype.{a.code}" for a in repo.archetypes(era.id, "rift")
                           if a.code not in arch)                    # dropped from the file
            if ej.get("race"):                                       # people of this era
                era.race = _race(ej["race"], tables, unknown, ej["id"])   # codes -> uuids (needs rift_traits)
            if ej.get("dress_code"):                                 # clothing rules
                era.dress_code = {k: v for k, v in ej["dress_code"].items() if k != "_comment"}   # as is
            repo.add(era)                                            # changed
        if unknown:                                                  # something points nowhere
            raise AppError(400, "catalog.unknown_code", "找不到這些代號：" + "、".join(unknown[:50]))
        repo.commit()                                                # all or nothing
    except Exception:
        repo.rollback()                                              # nothing of this import stays
        raise                                                        # AppError or DB error as is
    return {**seen, "not_in_file": missing, "counts": repo.counts()}   # what happened
```
註：race 只在同一次匯入也送了 rift_traits 時才能完整轉換；`seed_modules.py` 每次都一起送。

## 9. `backend/router/figure.py`（新增；這批只有匯入，其他路由在第 2～4 批）
```python
"""Admin API for figure generation (proposal_figure_gen v2). This batch: the catalog import."""
from typing import Any, Optional                                     # body types

from fastapi import APIRouter, Depends                               # routes
from pydantic import BaseModel                                       # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import catalog                                       # the logic
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # X-Admin-Key or Access

router = APIRouter(tags=["figure"])                                  # no player routes yet
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only


class CatalogIn(BaseModel):                                          # the files, as the seed reads them
    maid_traits: Optional[dict[str, Any]] = None                     # templates/maid/traits.json
    rift_traits: Optional[dict[str, Any]] = None                     # figures/rift/templates/traits.json
    levels: Optional[dict[str, Any]] = None                          # figures/rift/templates/levels.json
    eras: list[dict[str, Any]] = []                                  # eras/*/era.json


@admin_router.post("/catalog/import")
def import_catalog(body: CatalogIn, db: Session = Depends(get_db)) -> dict:
    return catalog.import_all(db, body.model_dump())                 # new / updated / not_in_file / counts
```

## 10. `backend/main.py`（修改一行）
```python
from router import asset, era, figure, maid, mansion, pbl, player   # noqa: E402 - game modules (player + admin)
...
for mod in (maid, mansion, player, pbl, asset, era, figure):         # + /api/v1/admin/catalog/import
```

## 11. `script/seed_modules.py`（修改：檔尾加這段）
```python
DATA = ERAS.parent                                                   # backend/data
call("POST", "/catalog/import", {                                    # every catalog row gets its uuid7 here
    "maid_traits": jload(DATA / "templates" / "maid" / "traits.json"),   # default maid traits
    "rift_traits": jload(DATA / "figures" / "rift" / "templates" / "traits.json"),   # default rift traits
    "levels": jload(DATA / "figures" / "rift" / "templates" / "levels.json"),   # 5 levels
    "eras": [jload(p) for p in sorted(ERAS.glob("*/era.json"))],     # 27 eras: words, weapons, suits, archetypes, race
})
```

---

## 12. `backend/tests/test_figure_gen.py`（新增；這批是匯入的測試）
```python
"""Catalog import: uuid7 per row, re-import keeps ids, codes -> uuids, unknown code fails everything, race and
dress code on the era. Test data only (unique keys / codes / ranks), deleted by id afterwards; throwaway DB only."""
import json                                                          # read the real era.json
from pathlib import Path                                             # repo paths

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete                                        # cleanup

from conftest import tkey                                            # unique codes
from core.database import SessionLocal                               # cleanup / read-back session
from main import api                                                 # the app
from model.era import Era                                            # test era rows
from model.figure import Archetype, Item, RiftLevel, TraitOption     # rows to check and clean

client = TestClient(api)                                             # one client
A = "/api/v1/admin"                                                  # admin prefix
DATA = Path(__file__).resolve().parents[1] / "data"                  # the real data folder
HONNOJI = json.loads((DATA / "eras/honnoji_1582/era.json").read_text(encoding="utf-8"))   # real era.json


@pytest.fixture
def made(admin_h):                                                   # what this test created
    m = {"era": tkey("e"), "keys": [], "levels": []}                 # unique era code, trait keys, level codes
    r = client.put(f"{A}/eras/{m['era']}", json={"no": 998, "region": "japan", "name": {"zh": "測試時代"}},
                   headers=admin_h)                                  # a test era
    assert r.status_code == 200, r.text                              # stored
    yield m                                                          # run the test
    with SessionLocal() as db:                                       # cleanup, only ours
        era = db.query(Era).filter(Era.code == m["era"]).one()       # our era
        db.execute(delete(Archetype).where(Archetype.era_id == era.id))   # its archetypes
        db.execute(delete(Item).where(Item.era_id == era.id))        # its items
        db.execute(delete(TraitOption).where(TraitOption.era_id == era.id))   # its words
        db.execute(delete(TraitOption).where(TraitOption.key.in_(m["keys"])))   # our default-template keys
        db.execute(delete(RiftLevel).where(RiftLevel.code.in_(m["levels"])))   # our levels
        db.delete(era)                                               # the era last (RESTRICT)
        db.commit()                                                  # done


def body(m: dict) -> dict:
    """The real honnoji era.json under the test era; its weapons / suits get test codes; 2 test default keys."""
    k_skin, k_fig = tkey("k"), tkey("k")                             # unique default-template keys
    m["keys"] += [k_skin, k_fig]                                     # cleanup
    lv = tkey("lv")                                                  # unique level code
    m["levels"].append(lv)                                           # cleanup
    era = json.loads(json.dumps(HONNOJI))                            # deep copy
    era["id"] = m["era"]                                             # our test era
    for w in era["weapon_pool"] + era["battle_suits"]:               # item codes are global: make them ours
        w["id"] = f"{m['era']}.{w['id']}"                            # unique per test
    era["thieves"]["archetypes"] = [{**era["thieves"]["archetypes"][0], "gender": [], "figure": ["f1"],
                                     "skin_bias": {}}]               # one archetype using our test key
    era["race"] = {"region": "japan", "negative": "blonde hair", "allow": {k_skin: ["s1"]}}   # our skin key
    rift = {"person": {k_skin: [{"id": "s1", "zh": "測膚", "en": "test skin", "weight": 2}],
                       k_fig: [{"id": "f1", "zh": "測體型", "en": "test figure", "weight": 1, "x": 5}]}}
    m["k_skin"], m["k_fig"] = k_skin, k_fig                          # for the checks
    return {"rift_traits": rift, "eras": [era],                      # default template + era
            "levels": {"levels": [{"id": lv, "rank": 900 + len(m["levels"]), "zh": "測面", "en_name": "Test",
                                   "en": "test mask", "stats": {"strength": [1, 2]}, "weight": 1, "mask_image": None}]}}


def test_import_and_reimport_keep_ids(admin_h, made):
    b = body(made)                                                   # test files
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # first import
    assert r.status_code == 200, r.text                              # accepted
    with SessionLocal() as db:                                       # read back from the DB
        era = db.query(Era).filter(Era.code == made["era"]).one()    # our era
        s1 = db.query(TraitOption).filter_by(key=made["k_skin"], code="s1").one()   # default option
        f1 = db.query(TraitOption).filter_by(key=made["k_fig"], code="f1").one()    # default option
        assert (s1.scope, s1.era_id, s1.name, s1.en, s1.weight) == ("rift", None, {"zh": "測膚"}, "test skin", 2.0)
        assert f1.data == {"x": 5}                                   # extra fields kept
        words = db.query(TraitOption).filter_by(era_id=era.id).count()   # era words
        assert words == sum(len(v) for v in HONNOJI["thieves"]["outfit_pool"].values())   # every word in
        items = db.query(Item).filter_by(era_id=era.id).all()        # weapons + suits
        assert len(items) == len(HONNOJI["weapon_pool"]) + len(HONNOJI["battle_suits"])   # 14 + 2
        yari = next(i for i in items if i.code == f"{made['era']}.honnoji_1582.yari")   # one weapon
        assert (yari.kind, yari.name, yari.stat, sorted(yari.users)) == ("weapon", {"zh": "槍"}, "strength", ["bandit", "maid"])
        suit = next(i for i in items if i.kind == "battle_suit")     # a battle suit
        assert suit.users == ["maid"]                                # from "for"
        a = db.query(Archetype).filter_by(era_id=era.id).one()       # the one archetype
        assert a.allow["figure"] == [str(f1.id)] and a.allow["gender"] == []   # codes -> uuids
        assert a.bias == {"skin": {}}                                # no bias in the test archetype
        assert era.race["allow"]["rift"][made["k_skin"]] == [str(s1.id)] and era.race["negative"] == "blonde hair"
        assert era.dress_code["rule"] == HONNOJI["dress_code"]["rule"]   # as is
        lv = db.query(RiftLevel).filter_by(code=made["levels"][0]).one()   # our level
        assert (lv.mask_prompt, lv.stats, lv.name["en"]) == ("test mask", {"strength": [1, 2]}, "Test")
        first = {str(x.id) for x in (s1, f1, yari, a, lv)}           # ids after import 1
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # same files again
    assert r.status_code == 200 and r.json()["new"] == 0, r.text     # nothing new
    with SessionLocal() as db:                                       # same ids
        again = {str(db.query(TraitOption).filter_by(key=made["k_skin"], code="s1").one().id),
                 str(db.query(TraitOption).filter_by(key=made["k_fig"], code="f1").one().id),
                 str(db.query(Item).filter_by(code=f"{made['era']}.honnoji_1582.yari").one().id),
                 str(db.query(Archetype).filter_by(code=HONNOJI["thieves"]["archetypes"][0]["id"],
                                                    era_id=yari.era_id).one().id),
                 str(db.query(RiftLevel).filter_by(code=made["levels"][0]).one().id)}
    assert again == first                                            # never a new id


def test_unknown_code_fails_everything(admin_h, made):
    b = body(made)                                                   # test files
    b["eras"][0]["thieves"]["archetypes"][0]["figure"] = ["nope"]    # points nowhere
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # import
    assert r.status_code == 400 and r.json()["code"] == "catalog.unknown_code", r.text   # refused
    assert "figure:nope" in r.json()["message"]                      # says which
    with SessionLocal() as db:                                       # nothing stayed
        assert db.query(TraitOption).filter(TraitOption.key.in_(made["keys"])).count() == 0
        assert db.query(Item).filter(Item.code.like(f"{made['era']}.%")).count() == 0


def test_dropped_rows_are_listed_not_switched_off(admin_h, made):
    b = body(made)                                                   # test files
    assert client.post(f"{A}/catalog/import", json=b, headers=admin_h).status_code == 200   # first import
    b["eras"][0]["weapon_pool"] = b["eras"][0]["weapon_pool"][1:]    # drop the first weapon
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # import again
    gone = f"{made['era']}.weapon.{made['era']}.honnoji_1582.yari"   # how it is listed
    assert r.status_code == 200 and gone in r.json()["not_in_file"], r.text   # listed
    with SessionLocal() as db:                                       # still active
        assert db.query(Item).filter_by(code=f"{made['era']}.honnoji_1582.yari").one().active is True


def test_import_needs_admin():
    assert client.post(f"{A}/catalog/import", json={}).status_code in (401, 403)   # no key, no import
```
註：測試只動自己建的鍵，不碰真正的 `skin` 鍵，所以 skin_bias 在測試裡是空的；真資料的 skin_bias（3 個典型人物）由第 13 節第 3 步用 honnoji 實際核對。

---

## 13. 驗證（寫完後我做）
1. 拋棄式 DB：`alembic upgrade head` → `downgrade 0015` → `upgrade head`。
2. 拋棄式 DB 跑全部測試（舊的 53 個＋新的 4 個）。
3. 拋棄式 DB 跑 `seed_modules.py`，用 API 讀回逐筆和 json 比對：
   - 特徵選項：女僕 15 種、竊賊 15 種的每個選項；honnoji 的 6 類服裝字詞。
   - honnoji：14 把武器、2 套戰鬥服、16 個典型人物（每個代號都換成 uuid，skin_bias 也是）。
   - 27 個時代的 race、honnoji 的 dress_code；5 個等級。
   - 再跑一次 seed：`new` 是 0，所有 id 不變。
4. 套到 dev 資料庫（`alembic upgrade head`）和重啟 API：要等您 OK，您下指令。
