"""Owner 12-04 "I want maid id": a maid's figure pictures carry her maid_id (her only key, 0055). ck_asset_owner
(0028's rule) let kind 'figure' have no maid_id; now 'figure' may carry maid_id (still no outfit / mansion / rift
member). Existing figure pictures whose figure_code is a maid id (game.maid) get maid_id = figure_code; era figures
that are not maids keep maid_id NULL.

Revision ID: 0056
Revises: 0055
"""
from alembic import op                                               # DDL

revision, down_revision = "0056", "0055"                             # after 0055_maid_key
branch_labels = depends_on = None                                    # no branches

GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # asset owner columns are guarded (0009); 0055 pattern
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # same transaction: back on at the end


def owner(no_owner: str, figure: str) -> str:                        # 0028's rule; figure = the 'figure' clause
    return f"""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL AND rift_member_id IS NULL)
          OR (kind IN ({no_owner}) AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL
              AND rift_member_id IS NULL)
          {figure}
          OR (kind IN ('rift_unmasked', 'rift_member') AND rift_member_id IS NOT NULL AND maid_id IS NULL
              AND mansion_id IS NULL AND player_id IS NULL)
          OR (kind IN ('weapon_hold', 'battle_pose') AND mansion_id IS NULL
              AND ((maid_id IS NOT NULL AND player_id IS NOT NULL) OR rift_member_id IS NOT NULL))
          OR (kind = 'pose' AND maid_id IS NOT NULL AND mansion_id IS NULL))
        """


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # 'figure' may now carry maid_id
    op.execute(owner("'scene', 'mask', 'team', 'media', 'model3d'",
                     "OR (kind = 'figure' AND outfit_id IS NULL AND mansion_id IS NULL AND rift_member_id IS NULL)"))
    op.execute(GUARD_OFF)                                            # allow setting maid_id on existing rows
    op.execute("UPDATE game.asset a SET maid_id = a.figure_code FROM game.maid m "
               "WHERE a.kind = 'figure' AND a.maid_id IS NULL AND m.id = a.figure_code")   # maids only
    op.execute(GUARD_ON)                                             # guard back on


def downgrade() -> None:
    op.execute(GUARD_OFF)
    op.execute("UPDATE game.asset SET maid_id = NULL WHERE kind = 'figure'")   # back to 0028's rule
    op.execute(GUARD_ON)
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")
    op.execute(owner("'scene', 'figure', 'mask', 'team', 'media', 'model3d'", ""))
