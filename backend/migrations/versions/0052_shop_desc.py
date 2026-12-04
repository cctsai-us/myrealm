"""商城 (owner 12-03): shop_item.description = the item's text in 4 languages, shown under its title.

Revision ID: 0052
Revises: 0051
"""
from alembic import op                                               # DDL

revision, down_revision = "0052", "0051"                             # after 0051_shop
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.shop_item ADD COLUMN description jsonb")   # {en, ja, zh_tw, zh_cn}; empty = none


def downgrade() -> None:
    op.execute("ALTER TABLE game.shop_item DROP COLUMN description")
