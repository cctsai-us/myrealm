"""Maids become shared identities (owner 2026-11-22: "the same maid, if not taken, can show up for selection again"),
and approved assets outlive their owners.

1. game.maid: one row per generated maid (look, about, personality, profile from gen_personas.roll_set), shared by
   the whole game. Candidate sets now point at maids (maid_candidate.maid_id) instead of holding a copy.
   - A maid is TAKEN while a player_maid row points at her (unique), OFFERED while she is in an open candidate set
     (maid_candidate.open, unique per maid), else AVAILABLE. Both are derived from rows that cascade with the player,
     so a deleted player's maid and the losers of a set or a reroll are available again without any extra step.
   Existing candidates become maids with the same id, so player_maid and asset rows keep pointing at the same person.
2. game.asset: candidate_id -> maid_id; every owner FK is ON DELETE SET NULL (an approved file is never deleted: its
   link is cut when the owner goes); origin (jsonb, set at registration) keeps whose it was. game.asset_guard now
   allows exactly one kind of change on approved/rejected rows: owner columns set to NULL by those FKs.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUARD_V2 = """
CREATE OR REPLACE FUNCTION game.asset_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'TRUNCATE' THEN
    RAISE EXCEPTION 'game.asset cannot be truncated' USING ERRCODE = 'restrict_violation';
  END IF;
  IF TG_OP = 'DELETE' THEN
    IF OLD.status = 'approved' THEN                                  -- approved files are kept forever
      RAISE EXCEPTION 'asset % is approved and cannot be deleted', OLD.id USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN OLD;                                                      -- pending / rejected may be deleted
  END IF;
  IF NOT ((NEW.maid_id IS NOT DISTINCT FROM OLD.maid_id OR NEW.maid_id IS NULL)
      AND (NEW.outfit_id IS NOT DISTINCT FROM OLD.outfit_id OR NEW.outfit_id IS NULL)
      AND (NEW.mansion_id IS NOT DISTINCT FROM OLD.mansion_id OR NEW.mansion_id IS NULL)) THEN
    RAISE EXCEPTION 'asset % owner can only be detached (set NULL)', OLD.id USING ERRCODE = 'restrict_violation';
  END IF;
  IF (NEW.id, NEW.kind, NEW.path, NEW.sha256, NEW.model, NEW.seed, NEW.prompt, NEW.style, NEW.variant, NEW.width,
      NEW.height, NEW.gpu_job_id, NEW.origin, NEW.created_at)
     IS DISTINCT FROM
     (OLD.id, OLD.kind, OLD.path, OLD.sha256, OLD.model, OLD.seed, OLD.prompt, OLD.style, OLD.variant, OLD.width,
      OLD.height, OLD.gpu_job_id, OLD.origin, OLD.created_at) THEN
    RAISE EXCEPTION 'asset % content cannot be changed (only its review)', OLD.id USING ERRCODE = 'restrict_violation';
  END IF;
  IF OLD.status <> 'pending' AND (NEW.status, NEW.review_note, NEW.reviewed_at, NEW.updated_at)
     IS DISTINCT FROM (OLD.status, OLD.review_note, OLD.reviewed_at, OLD.updated_at) THEN
    RAISE EXCEPTION 'asset % is % and cannot be changed', OLD.id, OLD.status USING ERRCODE = 'restrict_violation';
  END IF;
  RETURN NEW;
END
$$
"""


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.maid (
          id uuid NOT NULL,
          archetype text NOT NULL,                                   -- cand1 .. cand4 (personas.json)
          default_name text NOT NULL,
          registry_no text NOT NULL,                                 -- No.xxxxxx (association registry)
          image_seed bigint NOT NULL,                                -- seed for her portraits
          source_seed bigint NOT NULL,                               -- roll_set seed she came from
          traits_version integer NOT NULL,
          personas_version integer NOT NULL,
          height_cm smallint,
          signature_hex text,
          rare jsonb NOT NULL DEFAULT '[]'::jsonb,
          look jsonb NOT NULL,
          about jsonb NOT NULL,
          personality jsonb NOT NULL,
          profile jsonb NOT NULL,                                    -- role, age, expression, profile_card, backstory, interview
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid PRIMARY KEY (id),
          CONSTRAINT uq_maid_source_seed_archetype UNIQUE (source_seed, archetype)
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_archetype ON game.maid (archetype)")
    op.execute(                                                      # existing candidates become maids (same id)
        """
        INSERT INTO game.maid (id, archetype, default_name, registry_no, image_seed, source_seed, traits_version,
                               personas_version, height_cm, signature_hex, rare, look, about, personality, profile,
                               created_at)
        SELECT c.id, c.archetype, c.default_name, c.registry_no, c.image_seed, s.seed, s.traits_version,
               s.personas_version, c.height_cm, c.signature_hex, c.rare, c.look, c.about, c.personality, c.profile,
               c.created_at
        FROM game.maid_candidate c JOIN game.maid_candidate_set s ON s.id = c.set_id
        """
    )
    # candidates: a pointer to the maid + whether the set is still open
    op.execute("ALTER TABLE game.maid_candidate ADD COLUMN maid_id uuid")
    op.execute("ALTER TABLE game.maid_candidate ADD COLUMN open boolean NOT NULL DEFAULT false")
    op.execute("UPDATE game.maid_candidate c SET maid_id = c.id, open = (s.status = 'open') "
               "FROM game.maid_candidate_set s WHERE s.id = c.set_id")
    op.execute("ALTER TABLE game.maid_candidate ALTER COLUMN maid_id SET NOT NULL")
    op.execute("ALTER TABLE game.maid_candidate ADD CONSTRAINT fk_maid_candidate_maid_id_maid "
               "FOREIGN KEY (maid_id) REFERENCES game.maid (id)")
    op.execute("CREATE UNIQUE INDEX uq_maid_candidate_maid_id_open ON game.maid_candidate (maid_id) WHERE open")
    op.execute("CREATE INDEX ix_maid_candidate_maid_id ON game.maid_candidate (maid_id)")
    for col in ("default_name", "registry_no", "image_seed", "height_cm", "signature_hex", "rare", "look", "about",
                "personality", "profile"):
        op.execute(f"ALTER TABLE game.maid_candidate DROP COLUMN {col}")
    # chosen maid: points at the maid, who can be taken by one player at a time
    op.execute("ALTER TABLE game.player_maid ADD COLUMN maid_id uuid")
    op.execute("UPDATE game.player_maid pm SET maid_id = c.maid_id FROM game.maid_candidate c WHERE c.id = pm.candidate_id")
    op.execute("ALTER TABLE game.player_maid ALTER COLUMN maid_id SET NOT NULL")
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_maid_id_maid "
               "FOREIGN KEY (maid_id) REFERENCES game.maid (id)")
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT uq_player_maid_maid_id UNIQUE (maid_id)")
    op.execute("ALTER TABLE game.player_maid DROP COLUMN candidate_id")   # drops its FK and unique constraint
    # assets: maid instead of candidate, links cut (not rows deleted) when an owner goes, origin kept
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT fk_asset_candidate_id_maid_candidate")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT fk_asset_outfit_id_outfit")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT fk_asset_mansion_id_mansion")
    op.execute("ALTER TABLE game.asset RENAME COLUMN candidate_id TO maid_id")   # candidate ids = maid ids (above)
    op.execute("ALTER INDEX game.ix_asset_candidate_id RENAME TO ix_asset_maid_id")
    op.execute("ALTER TABLE game.asset ADD COLUMN origin jsonb NOT NULL DEFAULT '{}'::jsonb")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_maid_id_maid "
               "FOREIGN KEY (maid_id) REFERENCES game.maid (id) ON DELETE SET NULL")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_outfit_id_outfit "
               "FOREIGN KEY (outfit_id) REFERENCES game.outfit (id) ON DELETE SET NULL")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_mansion_id_mansion "
               "FOREIGN KEY (mansion_id) REFERENCES game.mansion (id) ON DELETE SET NULL")
    op.execute(
        """
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL))
        """
    )                                                                # owner required at registration (controller)
    op.execute(GUARD_V2)


def downgrade() -> None:
    """Back to per-player copies. Only for empty / throwaway DBs: refuses when maids exist outside candidate rows."""
    op.execute(
        """
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM game.maid m WHERE NOT EXISTS
                     (SELECT 1 FROM game.maid_candidate c WHERE c.id = m.id AND c.maid_id = m.id))
             OR EXISTS (SELECT 1 FROM game.maid_candidate WHERE id <> maid_id)
             OR EXISTS (SELECT 1 FROM game.asset WHERE status = 'approved') THEN
            RAISE EXCEPTION 'pooled maids or approved assets exist: downgrade would lose data';
          END IF;
        END $$
        """
    )
    op.execute("DROP TRIGGER asset_guard_row ON game.asset")          # rows are rewritten below
    op.execute("DELETE FROM game.asset WHERE maid_id IS NULL AND mansion_id IS NULL AND outfit_id IS NULL")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")
    for fk in ("fk_asset_maid_id_maid", "fk_asset_outfit_id_outfit", "fk_asset_mansion_id_mansion"):
        op.execute(f"ALTER TABLE game.asset DROP CONSTRAINT {fk}")
    op.execute("ALTER TABLE game.asset DROP COLUMN origin")
    op.execute("ALTER INDEX game.ix_asset_maid_id RENAME TO ix_asset_candidate_id")
    op.execute("ALTER TABLE game.asset RENAME COLUMN maid_id TO candidate_id")
    op.execute("ALTER TABLE game.player_maid ADD COLUMN candidate_id uuid")
    op.execute("UPDATE game.player_maid SET candidate_id = maid_id")
    op.execute("ALTER TABLE game.player_maid ALTER COLUMN candidate_id SET NOT NULL")
    op.execute("ALTER TABLE game.player_maid DROP COLUMN maid_id")
    for col, typ in (("default_name", "text"), ("registry_no", "text"), ("image_seed", "bigint"),
                     ("height_cm", "smallint"), ("signature_hex", "text"), ("rare", "jsonb"), ("look", "jsonb"),
                     ("about", "jsonb"), ("personality", "jsonb"), ("profile", "jsonb")):
        op.execute(f"ALTER TABLE game.maid_candidate ADD COLUMN {col} {typ}")
    op.execute("""UPDATE game.maid_candidate c SET default_name = m.default_name, registry_no = m.registry_no,
                  image_seed = m.image_seed, height_cm = m.height_cm, signature_hex = m.signature_hex, rare = m.rare,
                  look = m.look, about = m.about, personality = m.personality, profile = m.profile
                  FROM game.maid m WHERE m.id = c.maid_id""")
    for col in ("default_name", "registry_no", "image_seed", "rare", "look", "about", "personality", "profile"):
        op.execute(f"ALTER TABLE game.maid_candidate ALTER COLUMN {col} SET NOT NULL")
    op.execute("ALTER TABLE game.maid_candidate ALTER COLUMN rare SET DEFAULT '[]'::jsonb")
    op.execute("ALTER TABLE game.maid_candidate DROP COLUMN open")
    op.execute("ALTER TABLE game.maid_candidate DROP COLUMN maid_id")
    op.execute("DROP TABLE game.maid")
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_candidate_id_maid_candidate "
               "FOREIGN KEY (candidate_id) REFERENCES game.maid_candidate (id) ON DELETE CASCADE")
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT uq_player_maid_candidate_id UNIQUE (candidate_id)")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_candidate_id_maid_candidate FOREIGN KEY (candidate_id) "
               "REFERENCES game.maid_candidate (id) ON DELETE CASCADE")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_outfit_id_outfit FOREIGN KEY (outfit_id) "
               "REFERENCES game.outfit (id) ON DELETE CASCADE")
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT fk_asset_mansion_id_mansion FOREIGN KEY (mansion_id) "
               "REFERENCES game.mansion (id) ON DELETE CASCADE")
    op.execute(
        """
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND candidate_id IS NOT NULL AND mansion_id IS NULL)
          OR (kind = 'outfit' AND (candidate_id IS NOT NULL OR outfit_id IS NOT NULL) AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND mansion_id IS NOT NULL
              AND candidate_id IS NULL AND outfit_id IS NULL))
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION game.asset_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION 'game.asset cannot be truncated' USING ERRCODE = 'restrict_violation';
          END IF;
          IF OLD.status = 'approved' THEN
            RAISE EXCEPTION 'asset % is approved and cannot be changed or deleted', OLD.id
              USING ERRCODE = 'restrict_violation';
          END IF;
          IF TG_OP = 'DELETE' THEN
            RETURN OLD;
          END IF;
          IF OLD.status = 'rejected' THEN
            RAISE EXCEPTION 'asset % is rejected and cannot be changed', OLD.id USING ERRCODE = 'restrict_violation';
          END IF;
          IF (NEW.id, NEW.kind, NEW.candidate_id, NEW.outfit_id, NEW.mansion_id, NEW.path, NEW.sha256, NEW.model,
              NEW.seed, NEW.prompt, NEW.style, NEW.variant, NEW.width, NEW.height, NEW.gpu_job_id, NEW.created_at)
             IS DISTINCT FROM
             (OLD.id, OLD.kind, OLD.candidate_id, OLD.outfit_id, OLD.mansion_id, OLD.path, OLD.sha256, OLD.model,
              OLD.seed, OLD.prompt, OLD.style, OLD.variant, OLD.width, OLD.height, OLD.gpu_job_id, OLD.created_at) THEN
            RAISE EXCEPTION 'asset % content cannot be changed (only its review)', OLD.id
              USING ERRCODE = 'restrict_violation';
          END IF;
          RETURN NEW;
        END
        $$
        """
    )
    op.execute("CREATE TRIGGER asset_guard_row BEFORE UPDATE OR DELETE ON game.asset "
               "FOR EACH ROW EXECUTE FUNCTION game.asset_guard()")
