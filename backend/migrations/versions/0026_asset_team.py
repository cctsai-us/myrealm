"""game.asset kind 'team' (owner 11-29): one picture of 4 maids. No owner column (4 maids, not one); origin.team keeps
the maid ids and the layout code, like scene/figure/mask keep theirs. Builds on 0016's ck_asset_kind / ck_asset_owner."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0026"                                               # this migration
down_revision: Union[str, None] = "0025"                             # after era.data
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps
KINDS = ("'full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure', "
         "'mask', 'rift_unmasked', 'rift_member', 'weapon_hold', 'battle_pose', 'pose'")   # 0016's kinds


def owner(no_owner: str) -> str:                                     # 0016's rule; no_owner = the kinds without an owner column
    return f"""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ({no_owner}) AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL
              AND rift_member_id IS NULL)
          OR (kind IN ('rift_unmasked', 'rift_member') AND rift_member_id IS NOT NULL AND maid_id IS NULL
              AND mansion_id IS NULL AND player_id IS NULL)
          OR (kind IN ('weapon_hold', 'battle_pose') AND mansion_id IS NULL
              AND ((maid_id IS NOT NULL AND player_id IS NOT NULL) OR rift_member_id IS NOT NULL))
          OR (kind = 'pose' AND maid_id IS NOT NULL AND mansion_id IS NULL))
        """


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # one new kind
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({KINDS}, 'team'))")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # team: no owner column
    op.execute(owner("'scene', 'figure', 'mask', 'team'"))            # 0016's rule + team


def downgrade() -> None:
    op.execute("DELETE FROM game.asset WHERE kind = 'team' AND status <> 'approved'")   # guard keeps approved: then fails, on purpose
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # back to 0016's
    op.execute(owner("'scene', 'figure', 'mask'"))
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({KINDS}))")
