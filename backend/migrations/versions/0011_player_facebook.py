"""A player may come from Facebook too: line_user_id may be empty, facebook_user_id added (each unique when set).

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-24
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0010

revision: str = "0011"                                               # this migration
down_revision: Union[str, None] = "0010"                             # after asset review
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ALTER COLUMN line_user_id DROP NOT NULL")   # a Facebook-only player has none
    op.execute("ALTER TABLE game.player ADD COLUMN facebook_user_id text")          # Facebook's user id for this app
    op.execute("CREATE UNIQUE INDEX uq_player_facebook_user_id ON game.player (facebook_user_id) "
               "WHERE facebook_user_id IS NOT NULL")                 # one player per Facebook user


def downgrade() -> None:
    op.execute("DROP INDEX game.uq_player_facebook_user_id")         # reverse order
    op.execute("ALTER TABLE game.player DROP COLUMN facebook_user_id")
    op.execute("ALTER TABLE game.player ALTER COLUMN line_user_id SET NOT NULL")   # fails if a player has no LINE id
