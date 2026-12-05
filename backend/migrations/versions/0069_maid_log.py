"""game.maid_log (owner 12-05): everything that happens to a player's maid, one row each — joined, sortie / raid and
their results, attacked by another player, class start / skip / level up, wage paid / unpaid, left, stat regen. The game
reads it (and the running totals in player_maid.data.tally) to decide recovery and advancement later."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0069"                                               # this migration
down_revision: Union[str, None] = "0068"                             # after building_leasing
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.maid_log (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- her player (gone with the player)
        maid_id text NOT NULL,                                       -- her maid_id (12 letters)
        kind text NOT NULL,                                          -- joined, sortie, sortie_result, raid, raid_result, attacked, class_start, class_skip, level_up, wage_paid, wage_unpaid, left, regen
        data jsonb NOT NULL DEFAULT '{}'::jsonb,                     -- what happened, e.g. {"won": true, "foe": "...", "event": "..."}
        stats_before jsonb,                                          -- her four stats + level before, when they changed
        stats_after jsonb,                                           -- and after
        ref uuid,                                                    -- the battle / ledger row it belongs to
        at bigint NOT NULL DEFAULT sys.now_ms())""")                 # unix ms
    op.execute("CREATE INDEX ix_maid_log_maid_at ON game.maid_log (player_id, maid_id, at DESC)")   # one maid's history, newest first
    op.execute("CREATE INDEX ix_maid_log_kind_at ON game.maid_log (kind, at)")                      # by kind (the game's rules, the admin filter)


def downgrade() -> None:
    op.execute("DROP TABLE game.maid_log")                           # its indexes go with it
