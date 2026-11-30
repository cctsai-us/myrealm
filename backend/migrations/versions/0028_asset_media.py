"""game.asset kinds 'media' (an image in the media pool) and 'model3d' (a 3D model in the pool) (owner 11-29: "create a
media pool and a folder called meshy, i want to be able to pick from the pool and use in the game screen, bg, etc.").
No owner column: origin.pool keeps the folder and the source (e.g. a Meshy task id). Builds on 0026's rules."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0028"                                               # this migration
down_revision: Union[str, None] = "0027"                             # after the purge rule
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps
KINDS = ("'full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure', "
         "'mask', 'rift_unmasked', 'rift_member', 'weapon_hold', 'battle_pose', 'pose', 'team'")   # 0026's kinds


def owner(no_owner: str) -> str:                                     # 0026's rule; no_owner = the kinds without an owner column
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
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # two new kinds
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({KINDS}, 'media', 'model3d'))")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # pool items: no owner column
    op.execute(owner("'scene', 'figure', 'mask', 'team', 'media', 'model3d'"))
    op.execute("CREATE INDEX ix_asset_pool_folder ON game.asset ((origin->'pool'->>'folder')) WHERE kind IN ('media', 'model3d')")


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_asset_pool_folder")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # back to 0026's (fails while pool rows exist)
    op.execute(owner("'scene', 'figure', 'mask', 'team'"))
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({KINDS}))")
