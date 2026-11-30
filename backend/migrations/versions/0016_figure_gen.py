"""Figure generation (proposal_figure_gen v2 + files, CC 2026-11-26): catalog tables with uuid7 for every trait
option, item, archetype and rift level; rift members; per-era weapons (a player's maid / a rift member) with their
two pictures; render jobs; maid kinds and status; era race / dress code; asset links. Seeded through the admin API.
Latest era.json (CC 2026-11-26): weapons, battle suits and special moves belong to the era, so the three empty
site columns go (the upgrade refuses if any site still holds data in them).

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
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM game.site WHERE battle_suits <> '[]'::jsonb OR weapon_pool <> '[]'::jsonb
                                                OR special_move_pool <> '[]'::jsonb) THEN
            RAISE EXCEPTION 'a site still has battle_suits / weapon_pool / special_move_pool: move them to era.json first';
          END IF;
        END $$""")                                                   # never drop data silently
    op.execute("ALTER TABLE game.site DROP COLUMN battle_suits, DROP COLUMN weapon_pool, "
               "DROP COLUMN special_move_pool")                     # now in era.json -> game.item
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
          kind text NOT NULL,                                        -- weapon / battle_suit / special_move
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
          CONSTRAINT ck_item_kind CHECK (kind IN ('weapon', 'battle_suit', 'special_move')),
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
    op.execute("""
        ALTER TABLE game.site
          ADD COLUMN battle_suits jsonb NOT NULL DEFAULT '[]'::jsonb,
          ADD COLUMN weapon_pool jsonb NOT NULL DEFAULT '[]'::jsonb,
          ADD COLUMN special_move_pool jsonb NOT NULL DEFAULT '[]'::jsonb
        """)                                                         # back as 0013 made them (empty)
    for t in ("render_job", "player_era_weapon", "rift_era_weapon", "rift_member", "rift_level", "archetype",
              "item", "trait_option"):                               # children first
        op.execute(f"DROP TABLE game.{t}")                           # one table at a time
