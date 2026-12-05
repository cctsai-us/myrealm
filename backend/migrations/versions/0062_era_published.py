"""Owner 12-04: an era's own publish toggle (admin /eras page); the first-login maid grant draws from published eras.

Revision ID: 0062
Revises: 0061
"""
import sqlalchemy as sa                                              # column type
from alembic import op                                               # DDL

revision, down_revision = "0062", "0061"                             # after 0061_set_one
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.add_column("era", sa.Column("published", sa.Boolean, nullable=False, server_default=sa.false()), schema="game")   # off until the owner turns it on


def downgrade() -> None:
    op.drop_column("era", "published", schema="game")                # back to no toggle
