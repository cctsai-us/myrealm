"""Owner 12-04: no "owner" wording for a picture's character. Rename 0058's ck_asset_figure_one_owner to
ck_asset_figure_one_character (same rule: a 'figure' picture shows exactly one maid / fig / rift).

Revision ID: 0059
Revises: 0058
"""
from alembic import op                                               # DDL

revision, down_revision = "0059", "0058"                             # after 0058_fig_rift_tables
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset RENAME CONSTRAINT ck_asset_figure_one_owner TO ck_asset_figure_one_character")


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset RENAME CONSTRAINT ck_asset_figure_one_character TO ck_asset_figure_one_owner")
