"""Images and other generated files of maids, outfits and mansions (one table for all). A row is immutable once
approved: the trigger game.asset_guard refuses UPDATE and DELETE of approved rows (also through cascades from a
deleted player), refuses changes to the content of pending rows (only the review columns may change), refuses any
change to rejected rows (they may only be deleted), and refuses TRUNCATE.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.asset (
          id uuid NOT NULL,
          kind text NOT NULL,                                        -- full_body, face, outfit, exterior, floor_plan, room
          candidate_id uuid,                                         -- whose maid (a candidate, chosen or not)
          outfit_id uuid,                                            -- outfit shown / outfit reference image
          mansion_id uuid,                                           -- whose mansion
          path text NOT NULL,                                        -- absolute path under ASSET_ROOT
          sha256 text NOT NULL,                                      -- of the file, computed by the server
          model text NOT NULL,                                       -- e.g. z_image_turbo
          seed bigint,
          prompt text,
          style text,                                                -- personas.json shared.styles key
          variant text,                                              -- e.g. 1F, v0
          width integer,
          height integer,
          gpu_job_id text,                                           -- gpu_mgmt job that made it
          status text NOT NULL DEFAULT 'pending',                    -- pending, approved, rejected
          review_note text,
          reviewed_at bigint,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_asset PRIMARY KEY (id),
          CONSTRAINT fk_asset_candidate_id_maid_candidate FOREIGN KEY (candidate_id) REFERENCES game.maid_candidate (id) ON DELETE CASCADE,
          CONSTRAINT fk_asset_outfit_id_outfit FOREIGN KEY (outfit_id) REFERENCES game.outfit (id) ON DELETE CASCADE,
          CONSTRAINT fk_asset_mansion_id_mansion FOREIGN KEY (mansion_id) REFERENCES game.mansion (id) ON DELETE CASCADE,
          CONSTRAINT uq_asset_path UNIQUE (path),
          CONSTRAINT ck_asset_kind CHECK (kind IN ('full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room')),
          CONSTRAINT ck_asset_status CHECK (status IN ('pending', 'approved', 'rejected')),
          CONSTRAINT ck_asset_sha256 CHECK (sha256 ~ '^[0-9a-f]{64}$'),
          CONSTRAINT ck_asset_owner CHECK (
            (kind IN ('full_body', 'face') AND candidate_id IS NOT NULL AND mansion_id IS NULL)
            OR (kind = 'outfit' AND (candidate_id IS NOT NULL OR outfit_id IS NOT NULL) AND mansion_id IS NULL)
            OR (kind IN ('exterior', 'floor_plan', 'room') AND mansion_id IS NOT NULL
                AND candidate_id IS NULL AND outfit_id IS NULL))
        )
        """
    )
    op.execute("CREATE INDEX ix_asset_candidate_id ON game.asset (candidate_id)")
    op.execute("CREATE INDEX ix_asset_outfit_id ON game.asset (outfit_id)")
    op.execute("CREATE INDEX ix_asset_mansion_id ON game.asset (mansion_id)")
    op.execute("CREATE INDEX ix_asset_status_created_at ON game.asset (status, created_at)")
    op.execute(
        """
        CREATE FUNCTION game.asset_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION 'game.asset cannot be truncated' USING ERRCODE = 'restrict_violation';
          END IF;
          IF OLD.status = 'approved' THEN                            -- approved: frozen forever
            RAISE EXCEPTION 'asset % is approved and cannot be changed or deleted', OLD.id
              USING ERRCODE = 'restrict_violation';
          END IF;
          IF TG_OP = 'DELETE' THEN                                   -- pending / rejected may be deleted
            RETURN OLD;
          END IF;
          IF OLD.status = 'rejected' THEN                            -- rejected: delete only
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
    op.execute("CREATE TRIGGER asset_guard_truncate BEFORE TRUNCATE ON game.asset "
               "FOR EACH STATEMENT EXECUTE FUNCTION game.asset_guard()")


def downgrade() -> None:
    op.execute("DROP TABLE game.asset")                              # drops its triggers too
    op.execute("DROP FUNCTION game.asset_guard()")
