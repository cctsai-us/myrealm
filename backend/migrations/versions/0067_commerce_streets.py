"""game.estate_commerce (owner 12-05 "I WANT THE REAL MAP"): the grid params give way to real OSM streets + default widths
per kind. Fields = templates/estates/commerce.json."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0067"                                               # this migration
down_revision: Union[str, None] = "0066"                             # after account_escrow
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.estate_commerce ADD COLUMN streets jsonb NOT NULL DEFAULT '[]'::jsonb")   # [{osm, kind, w_m, pts}]
    op.execute("ALTER TABLE game.estate_commerce ADD COLUMN kind_w_m jsonb NOT NULL DEFAULT '{}'::jsonb")  # {kind: metres}
    op.execute("ALTER TABLE game.estate_commerce DROP COLUMN grid")  # the grid is gone


def downgrade() -> None:
    op.execute("ALTER TABLE game.estate_commerce ADD COLUMN grid jsonb NOT NULL DEFAULT '{}'::jsonb")
    op.execute("ALTER TABLE game.estate_commerce DROP COLUMN kind_w_m")
    op.execute("ALTER TABLE game.estate_commerce DROP COLUMN streets")
