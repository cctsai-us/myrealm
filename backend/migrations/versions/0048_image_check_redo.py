"""建議移除 重畫 (owner 12-03, A): image_check.redo = the slots removed with an old source picture, drawn again when the
new source is approved: {"era", "figure_code", "set", "source", "slots": [...]}; slots empty = all queued.

Revision ID: 0048
Revises: 0047
"""
from alembic import op                                               # DDL

revision, down_revision = "0048", "0047"                             # after image_check
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.image_check ADD COLUMN redo jsonb")  # NULL = nothing removed with it


def downgrade() -> None:
    op.execute("ALTER TABLE game.image_check DROP COLUMN redo")
