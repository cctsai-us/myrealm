"""建議移除 刪除 (owner 12-03): image_check.state + 'deleted' (a picture removed with its data from the 建議移除 tab).

Revision ID: 0050
Revises: 0049
"""
from alembic import op                                               # DDL

revision, down_revision = "0050", "0049"                             # after 0049_player_sim
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.image_check DROP CONSTRAINT image_check_state_check")   # open / kept / redrawn
    op.execute("ALTER TABLE game.image_check ADD CONSTRAINT image_check_state_check "
               "CHECK (state IN ('open', 'kept', 'redrawn', 'deleted'))")              # + deleted


def downgrade() -> None:
    op.execute("ALTER TABLE game.image_check DROP CONSTRAINT image_check_state_check")
    op.execute("ALTER TABLE game.image_check ADD CONSTRAINT image_check_state_check CHECK (state IN ('open', 'kept', 'redrawn'))")
