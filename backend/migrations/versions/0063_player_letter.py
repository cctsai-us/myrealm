"""game.player_letter (owner 12-04): the envelope's inbox. One row per letter sent to a player (kind "event" for now;
other kinds later), with when it was sent and when the player first opened it (players vs letters: sent ts, click ts)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0063"                                               # this migration
down_revision: Union[str, None] = "0062"                             # after era.published
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.player_letter (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app (IdMixin)
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- gone with the player
        kind text NOT NULL,                                          -- event (other kinds later)
        era_code text NOT NULL,                                      -- honnoji_1582 (era.json code, not an FK)
        event_id text NOT NULL,                                      -- the event's 12-letter id in era.json
        sent_at bigint NOT NULL DEFAULT sys.now_ms(),                -- sent ts, unix ms (0001)
        clicked_at bigint)""")                                       # click ts: first open, null = unread
    op.execute("CREATE INDEX ix_player_letter_player_sent ON game.player_letter (player_id, sent_at DESC)")   # a player's newest first


def downgrade() -> None:
    op.execute("DROP TABLE game.player_letter")                      # the inbox (its index goes with it)
