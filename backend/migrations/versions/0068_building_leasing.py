"""game.estate_building.leasing (owner 12-05): 招租中 — the building can be leased now; the app can show only these.
Existing rows: true when under 4 floors (owner: "BY DEFAULT SET IT = TRUE TO THOSE <4 FLOOR")."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0068"                                               # this migration
down_revision: Union[str, None] = "0067"                             # after commerce_streets
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.estate_building ADD COLUMN leasing boolean NOT NULL DEFAULT false")   # 招租中
    op.execute("UPDATE game.estate_building SET leasing = floors < 4")   # the owner's default


def downgrade() -> None:
    op.execute("ALTER TABLE game.estate_building DROP COLUMN leasing")
