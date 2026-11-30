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
