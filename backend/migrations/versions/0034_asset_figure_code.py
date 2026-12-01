"""game.asset.figure_code (owner 11-30: every scene page needs its figures).
The era.json universe.figure id (12 letters) this picture shows; NULL = not a figure picture."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0034"                                               # this migration
down_revision: Union[str, None] = "0033"                             # after asset.outfit_code
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN figure_code text")  # not an FK: figures live in era.json, not a table
    op.execute("CREATE INDEX ix_asset_figure_code ON game.asset (figure_code) WHERE figure_code IS NOT NULL")   # his pictures


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_asset_figure_code")               # index first
    op.execute("ALTER TABLE game.asset DROP COLUMN figure_code")     # then the column
