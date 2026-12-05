"""game.player_identity (owner 12-04): one row per sign-in account (line, google, facebook, threads, apple)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0064"                                               # this migration
down_revision: Union[str, None] = "0063"                             # after player_letter
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.player_identity (
        provider text NOT NULL,                                      -- line / google / facebook / threads / apple
        sub text NOT NULL,                                           -- the provider's user id
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- gone with the player
        created_at bigint NOT NULL DEFAULT sys.now_ms(),             -- first sign-in with it, unix ms
        PRIMARY KEY (provider, sub))""")                             # one player per account
    op.execute("CREATE INDEX ix_player_identity_player ON game.player_identity (player_id)")   # a player's accounts
    op.execute("""INSERT INTO game.player_identity (provider, sub, player_id)
        SELECT 'line', line_user_id, id FROM game.player WHERE line_user_id IS NOT NULL""")   # existing LINE ids
    op.execute("""INSERT INTO game.player_identity (provider, sub, player_id)
        SELECT 'facebook', facebook_user_id, id FROM game.player WHERE facebook_user_id IS NOT NULL""")   # existing FB ids


def downgrade() -> None:
    op.execute("DROP TABLE game.player_identity")                    # old columns still hold the ids
