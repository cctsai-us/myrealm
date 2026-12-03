"""遊戲內好友 (owner 12-02): game.friend, one row per pair of players (pending -> accepted); game.player.friend_code,
12 random letters (owner 11-28 id rule), made the first time the player opens 好友 (empty until then, so no backfill).

Revision ID: 0043
Revises: 0042
"""
from alembic import op                                               # DDL

revision, down_revision = "0043", "0042"                             # after asset sizes
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("""CREATE TABLE game.friend (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- who asked
        friend_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- who was asked
        status text NOT NULL CHECK (status IN ('pending', 'accepted')),         -- waiting / friends
        created_at bigint NOT NULL DEFAULT sys.now_ms(),             -- unix ms of the ask
        accepted_at bigint,                                          -- unix ms of the yes
        CHECK (player_id <> friend_id))""")                          # never oneself
    op.execute("CREATE UNIQUE INDEX ux_friend_pair ON game.friend (LEAST(player_id, friend_id), GREATEST(player_id, friend_id))")   # one row per pair, either direction
    op.execute("CREATE INDEX ix_friend_friend ON game.friend (friend_id, status)")   # asks waiting for me, my friends
    op.execute("CREATE INDEX ix_friend_player ON game.friend (player_id, status)")   # my asks, my friends
    op.execute("ALTER TABLE game.player ADD COLUMN friend_code text UNIQUE")          # 12 letters; empty until first needed


def downgrade() -> None:
    op.execute("ALTER TABLE game.player DROP COLUMN friend_code")    # codes gone
    op.execute("DROP TABLE game.friend")                             # friends gone
