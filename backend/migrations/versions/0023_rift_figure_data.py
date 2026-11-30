"""game.rift_member and game.figure hold one full record of templates/era/rift.json / figure.json in data (jsonb);
their old columns go away. Rifts are made ahead: player, site and Event are filled when one is assigned."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0023"                                               # this migration
down_revision: Union[str, None] = "0022"                             # after the player_maid archive
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps
RIFT_OLD = ("level_id", "archetype_id", "traits", "stats", "prompt", "negative", "seed",
            "unmasked_asset_id", "unmasked_url", "image_asset_id", "image_url")   # old rift design
FIG_OLD = ("name", "title", "historical", "design", "reference_images", "full_asset_id", "bust_crop")   # old figure design


def upgrade() -> None:
    op.execute("""ALTER TABLE game.rift_member
        ADD COLUMN player_id uuid REFERENCES game.player (id) ON DELETE CASCADE,   -- set when assigned
        ADD COLUMN site_id uuid REFERENCES game.site (id) ON DELETE RESTRICT,      -- set when assigned
        ADD COLUMN event_id uuid REFERENCES game.event (id) ON DELETE RESTRICT,    -- set when assigned
        ADD COLUMN data jsonb NOT NULL DEFAULT '{}'::jsonb""")                     # the whole rift
    for c in RIFT_OLD:
        op.execute(f"ALTER TABLE game.rift_member DROP COLUMN {c} CASCADE")   # old column and what hangs on it
    op.execute("""ALTER TABLE game.figure
        ADD COLUMN era_id uuid REFERENCES game.era (id) ON DELETE RESTRICT,        -- his / her era
        ADD COLUMN data jsonb NOT NULL DEFAULT '{}'::jsonb""")                     # the whole figure (+ maid)
    for c in FIG_OLD:
        op.execute(f"ALTER TABLE game.figure DROP COLUMN {c} CASCADE")        # old column and what hangs on it


def downgrade() -> None:
    raise RuntimeError("0023 drops columns and their data; restore from a backup instead")   # no silent half-restore
