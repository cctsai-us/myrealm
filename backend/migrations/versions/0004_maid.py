"""Generated maids: candidate sets rolled per player with script/personas/gen_personas.py roll_set (full snapshot as
JSONB), the player's chosen maid with the name the player gave her, trust value with history, the outfit catalog and
which maid owns/wears which outfit, and the word list that blocks bad maid names (seeded through the admin API).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.word_block (
          id uuid NOT NULL,
          word text NOT NULL,                                        -- normalized: NFKC, lower case, no spaces
          note text,
          active boolean NOT NULL DEFAULT true,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_word_block PRIMARY KEY (id),
          CONSTRAINT uq_word_block_word UNIQUE (word),
          CONSTRAINT ck_word_block_word CHECK (length(word) BETWEEN 1 AND 50)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.maid_candidate_set (
          id uuid NOT NULL,
          player_id uuid NOT NULL,
          seed bigint NOT NULL,                                      -- roll_set seed: same seed, same maids
          traits_version integer NOT NULL,                           -- traits.json version used
          personas_version integer NOT NULL,                         -- personas.json version used
          status text NOT NULL DEFAULT 'open',                       -- open: not chosen yet; chosen
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid_candidate_set PRIMARY KEY (id),
          CONSTRAINT fk_maid_candidate_set_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_maid_candidate_set_status CHECK (status IN ('open', 'chosen'))
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_candidate_set_player_id ON game.maid_candidate_set (player_id)")
    op.execute("CREATE UNIQUE INDEX uq_maid_candidate_set_player_id_open ON game.maid_candidate_set (player_id) "
               "WHERE status = 'open'")                              # two first calls at once: one set only
    op.execute(
        """
        CREATE TABLE game.maid_candidate (
          id uuid NOT NULL,
          set_id uuid NOT NULL,
          player_id uuid NOT NULL,                                   -- copy of the set's player, for lookups
          slot smallint NOT NULL,                                    -- 0-3, order in the line-up
          archetype text NOT NULL,                                   -- cand1 .. cand4 (personas.json)
          default_name text NOT NULL,
          registry_no text NOT NULL,                                 -- No.xxxxxx (association registry)
          image_seed bigint NOT NULL,                                -- seed for her portraits
          height_cm smallint,
          signature_hex text,                                        -- signature colour, #RRGGBB
          rare jsonb NOT NULL DEFAULT '[]'::jsonb,                   -- rare traits, e.g. ["eye_color:紫羅蘭"]
          look jsonb NOT NULL,                                       -- every rolled trait (traits.json entries)
          about jsonb NOT NULL,                                      -- birthday, likes, dislikes, hobby ...
          personality jsonb NOT NULL,
          profile jsonb NOT NULL,                                    -- role, age, expression, profile_card, backstory, interview
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid_candidate PRIMARY KEY (id),
          CONSTRAINT fk_maid_candidate_set_id_maid_candidate_set FOREIGN KEY (set_id) REFERENCES game.maid_candidate_set (id) ON DELETE CASCADE,
          CONSTRAINT fk_maid_candidate_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT uq_maid_candidate_set_id_archetype UNIQUE (set_id, archetype),
          CONSTRAINT uq_maid_candidate_set_id_slot UNIQUE (set_id, slot)
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_candidate_player_id ON game.maid_candidate (player_id)")
    op.execute(
        """
        CREATE TABLE game.player_maid (
          id uuid NOT NULL,
          player_id uuid NOT NULL,
          candidate_id uuid NOT NULL,                                -- the candidate she was (her snapshot)
          name text NOT NULL,                                        -- {女僕名}: given by the player
          is_active boolean NOT NULL DEFAULT true,                   -- the maid who answers in the LINE chat
          chosen_at bigint NOT NULL DEFAULT sys.now_ms(),
          trust integer NOT NULL DEFAULT 0,                          -- 信賴值, history in maid_trust_event
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_player_maid PRIMARY KEY (id),
          CONSTRAINT fk_player_maid_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_player_maid_candidate_id_maid_candidate FOREIGN KEY (candidate_id) REFERENCES game.maid_candidate (id) ON DELETE CASCADE,
          CONSTRAINT uq_player_maid_candidate_id UNIQUE (candidate_id),
          CONSTRAINT ck_player_maid_name CHECK (char_length(name) BETWEEN 1 AND 20),
          CONSTRAINT ck_player_maid_trust CHECK (trust >= 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_player_maid_player_id ON game.player_maid (player_id)")
    op.execute("CREATE UNIQUE INDEX uq_player_maid_player_id_active ON game.player_maid (player_id) WHERE is_active")
    op.execute(
        """
        CREATE TABLE game.maid_trust_event (
          id uuid NOT NULL,
          player_maid_id uuid NOT NULL,
          delta integer NOT NULL,                                    -- asked change (+/-)
          trust_after integer NOT NULL,                              -- value after the change (never below 0)
          reason text NOT NULL,
          at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid_trust_event PRIMARY KEY (id),
          CONSTRAINT fk_maid_trust_event_player_maid_id_player_maid FOREIGN KEY (player_maid_id) REFERENCES game.player_maid (id) ON DELETE CASCADE,
          CONSTRAINT ck_maid_trust_event_delta CHECK (delta <> 0),
          CONSTRAINT ck_maid_trust_event_reason CHECK (length(reason) BETWEEN 1 AND 200)
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_trust_event_player_maid_id_at ON game.maid_trust_event (player_maid_id, at)")
    op.execute(
        """
        CREATE TABLE game.outfit (
          id uuid NOT NULL,
          code text NOT NULL,                                        -- stable key used by the API
          name text NOT NULL,
          description text,
          archetype text,                                            -- only for this archetype; NULL: anyone
          reference_path text,                                       -- reference image on the asset disk
          active boolean NOT NULL DEFAULT true,
          sort integer NOT NULL DEFAULT 0,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_outfit PRIMARY KEY (id),
          CONSTRAINT uq_outfit_code UNIQUE (code),
          CONSTRAINT ck_outfit_code CHECK (code ~ '^[a-z][a-z0-9_]{0,63}$')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.maid_outfit (
          player_maid_id uuid NOT NULL,
          outfit_id uuid NOT NULL,
          unlocked_at bigint NOT NULL DEFAULT sys.now_ms(),
          worn boolean NOT NULL DEFAULT false,                       -- at most one worn per maid
          CONSTRAINT pk_maid_outfit PRIMARY KEY (player_maid_id, outfit_id),
          CONSTRAINT fk_maid_outfit_player_maid_id_player_maid FOREIGN KEY (player_maid_id) REFERENCES game.player_maid (id) ON DELETE CASCADE,
          CONSTRAINT fk_maid_outfit_outfit_id_outfit FOREIGN KEY (outfit_id) REFERENCES game.outfit (id)
        )
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_maid_outfit_player_maid_id_worn ON game.maid_outfit (player_maid_id) WHERE worn")


def downgrade() -> None:
    for t in ("maid_outfit", "outfit", "maid_trust_event", "player_maid", "maid_candidate", "maid_candidate_set",
              "word_block"):
        op.execute(f"DROP TABLE game.{t}")
