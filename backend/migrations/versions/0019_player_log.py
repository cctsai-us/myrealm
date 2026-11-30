"""Rename game.player_event (login and behavior log) to game.player_log; its indexes follow the new name."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0019"                                               # this migration
down_revision: Union[str, None] = "0018"                             # after item.normal / sids
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.player_event RENAME TO player_log")   # same rows, new name
    op.execute("ALTER INDEX game.ix_player_event_player_id_at RENAME TO ix_player_log_player_id_at")   # one player's log
    op.execute("ALTER INDEX game.ix_player_event_kind_at RENAME TO ix_player_log_kind_at")             # by kind
    op.execute("ALTER TABLE game.player_log RENAME CONSTRAINT pk_player_event TO pk_player_log")      # primary key


def downgrade() -> None:
    op.execute("ALTER TABLE game.player_log RENAME CONSTRAINT pk_player_log TO pk_player_event")      # back
    op.execute("ALTER INDEX game.ix_player_log_kind_at RENAME TO ix_player_event_kind_at")             # back
    op.execute("ALTER INDEX game.ix_player_log_player_id_at RENAME TO ix_player_event_player_id_at")   # back
    op.execute("ALTER TABLE game.player_log RENAME TO player_event")                                   # back
