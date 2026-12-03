"""測試員 (owner 12-02): game.player.tester_since = when the admin ticked 測試員 (unix ms); NULL = a normal player.
A tester's slot spins are counted from that moment (拉霸機 › 指定結果: her next spin is spin 1 again).

Revision ID: 0046
Revises: 0045
"""
from alembic import op                                               # DDL

revision, down_revision = "0046", "0045"                             # after 搜寶 wallet
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ADD COLUMN tester_since bigint")   # NULL for everyone now


def downgrade() -> None:
    op.execute("ALTER TABLE game.player DROP COLUMN tester_since")
