"""Archive the chosen maid (owner 11-28: ARCHIVE IT): game.player_maid and game.maid_trust_event move to schema
archive with all their rows; the game no longer uses them. Outfits stay (maid_outfit still points at player_maid)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0022"                                               # this migration
down_revision: Union[str, None] = "0021"                             # after era.universe
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS archive")                 # kept, not used by the game
    op.execute("ALTER TABLE game.maid_trust_event SET SCHEMA archive")   # trust history, rows kept
    op.execute("ALTER TABLE game.player_maid SET SCHEMA archive")     # the chosen maid, rows kept


def downgrade() -> None:
    op.execute("ALTER TABLE archive.player_maid SET SCHEMA game")     # back
    op.execute("ALTER TABLE archive.maid_trust_event SET SCHEMA game")   # back
