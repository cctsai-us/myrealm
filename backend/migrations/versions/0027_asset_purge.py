"""game.asset_guard lets the maid delete API remove approved assets (owner 11-29: "Del both media and data").
Only inside a transaction that ran SET LOCAL myrealm.purge = 'on' (AssetRepo.purge); everywhere else as before.
The function is the current one (0010) with only the DELETE rule changed."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0027"                                               # this migration
down_revision: Union[str, None] = "0026"                             # after asset kind 'team'
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps

KEEP = "IF OLD.status = 'approved' THEN                                  -- approved files are kept"   # 0010's rule
PURGE = ("IF OLD.status = 'approved' AND current_setting('myrealm.purge', true) IS DISTINCT FROM 'on' THEN"
         "   -- kept, except the maid delete API (0027)")        # the new rule


def body(rule: str) -> str:                                          # game.asset_guard with one DELETE rule
    return f"""
CREATE OR REPLACE FUNCTION game.asset_guard() RETURNS trigger LANGUAGE plpgsql AS $function$
BEGIN
  IF TG_OP = 'TRUNCATE' THEN                                         -- never wipe the table
    RAISE EXCEPTION 'game.asset cannot be truncated' USING ERRCODE = 'restrict_violation';
  END IF;
  IF TG_OP = 'DELETE' THEN
    {rule}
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
$function$"""


def upgrade() -> None:
    op.execute(body(PURGE))                                          # approved: deletable only with myrealm.purge


def downgrade() -> None:
    op.execute(body(KEEP))                                           # back to 0010: approved never deleted
