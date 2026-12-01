"""game.player_era (owner 11-30): the picture set k (1..X, setting era_image_sets) each player sees for an era's maids
and rifts. Which rift is in which event, and its level, is the same for every player (era.json); only k differs."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0035"                                               # this migration
down_revision: Union[str, None] = "0034"                             # after asset.figure_code
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.player_era (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app (IdMixin)
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- gone with the player
        era_code text NOT NULL,                                      -- honnoji_1582 (era.json code, not an FK)
        k smallint NOT NULL,                                         -- picture set 1..X
        created_at bigint NOT NULL DEFAULT sys.now_ms(),             -- unix ms (0001)
        UNIQUE (player_id, era_code))""")                            # one set per player per era


def downgrade() -> None:
    op.execute("DROP TABLE game.player_era")                         # picture sets
