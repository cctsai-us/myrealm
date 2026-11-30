"""game.era.universe (0021) becomes game.era.data: it holds one whole era of templates/era.json (owner 11-28: store
the entire json), like game.maid.data (0020) and game.figure.data / game.rift_member.data (0023). Every row's
universe is still {} on dev, so nothing is lost."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0025"                                               # this migration
down_revision: Union[str, None] = "0024"                             # after ck_maid_era_place
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.era RENAME COLUMN universe TO data")   # same jsonb column, new meaning: the whole era


def downgrade() -> None:
    op.execute("ALTER TABLE game.era RENAME COLUMN data TO universe")   # back to the 0021 name
