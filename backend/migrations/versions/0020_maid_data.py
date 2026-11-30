"""game.maid holds one full maid of templates/era/maid.json in data (jsonb); the old persona columns go away;
famous_code becomes figure_id."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0020"                                               # this migration
down_revision: Union[str, None] = "0019"                             # after player_log
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps
OLD = ("archetype", "default_name", "registry_no", "look", "about", "personality", "profile", "rare", "height_cm",
       "signature_hex", "traits_version", "personas_version", "image_seed", "source_seed",
       "image_asset_id", "image_url")                                # old persona design, not in the new schema


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid ADD COLUMN data jsonb NOT NULL DEFAULT '{}'::jsonb")   # the whole maid
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT IF EXISTS uq_maid_source_seed_archetype")   # old roll key
    for c in OLD:
        op.execute(f"ALTER TABLE game.maid DROP COLUMN {c} CASCADE")  # old column and anything built on it
    op.execute("ALTER TABLE game.maid RENAME COLUMN famous_code TO figure_id")   # her figure's id (new schema)
    op.execute("ALTER TABLE game.maid RENAME CONSTRAINT ck_maid_famous TO ck_maid_figure")   # same check, new name
    op.execute("ALTER INDEX game.uq_maid_player_id_era_id_famous_code RENAME TO uq_maid_player_id_era_id_figure_id")   # one per player + era + figure


def downgrade() -> None:
    raise RuntimeError("0020 drops columns and their data; restore from a backup instead")   # no silent half-restore
