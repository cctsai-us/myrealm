"""asset.sizes: widths of the small WebP copies kept in S3 next to the original (owner 12-01), e.g. [512, 1024].

Revision ID: 0042
Revises: 0041
"""
from alembic import op                                               # DDL

revision, down_revision = "0042", "0041"                             # after the economy runs
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN sizes jsonb NOT NULL DEFAULT '[]'::jsonb")   # [] = no small copies yet


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP COLUMN sizes")           # back to originals only
