"""模擬玩家 (owner 12-03): game.player.sim = a tester made by script/e2e/sim.py for the economy simulation; it plays
with setting sim_settings instead of tester_settings. false for everyone now.

Revision ID: 0049
Revises: 0048
"""
from alembic import op                                               # DDL

revision, down_revision = "0049", "0048"                             # after 0048_image_check_redo
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ADD COLUMN sim boolean NOT NULL DEFAULT false")   # nobody is a 模擬玩家 yet


def downgrade() -> None:
    op.execute("ALTER TABLE game.player DROP COLUMN sim")
