"""Asset review can be changed after the fact (owner 2026-11-24): approved <-> rejected, with its note and time.
game.asset_guard v3 = 0009's v2 with the last rule relaxed; everything else stays: no TRUNCATE, approved rows are
never deleted, owners can only be detached (set NULL), the file and how it was made (path, sha256, model, ...) never
change. A reviewed row can go back to neither pending nor any status other than approved/rejected.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-24
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0009

revision: str = "0010"                                               # this migration
down_revision: Union[str, None] = "0009"                             # after the maid pool (guard v2)
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

GUARD_V3 = """
CREATE OR REPLACE FUNCTION game.asset_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'TRUNCATE' THEN                                         -- never wipe the table
    RAISE EXCEPTION 'game.asset cannot be truncated' USING ERRCODE = 'restrict_violation';
  END IF;
  IF TG_OP = 'DELETE' THEN
    IF OLD.status = 'approved' THEN                                  -- approved files are kept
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
      OLD.height, OLD.gpu_job_id, OLD.origin, OLD.created_at) THEN    -- the file itself never changes
    RAISE EXCEPTION 'asset % content cannot be changed (only its review)', OLD.id USING ERRCODE = 'restrict_violation';
  END IF;
  IF OLD.status <> 'pending' AND NEW.status NOT IN ('approved', 'rejected') THEN   -- reviewed: approved <-> rejected only
    RAISE EXCEPTION 'asset % is % and can only become approved or rejected', OLD.id, OLD.status
      USING ERRCODE = 'restrict_violation';
  END IF;
  RETURN NEW;                                                        -- status / review_note / reviewed_at may change
END
$$
"""


def upgrade() -> None:
    op.execute(GUARD_V3)                                             # same triggers, new function body


def downgrade() -> None:
    from importlib import import_module                              # 0009's v2 text, not a copy
    op.execute(import_module("migrations.versions.0009_maid_pool").GUARD_V2)
