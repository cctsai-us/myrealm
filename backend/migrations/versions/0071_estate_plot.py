"""game.estate_plot (owner 12-05): squares along named streets, numbered; buildings take whole squares and get an address
(square_id + '_' + squares). Fields = templates/estates/plot.json. Also estate_building.address and estate_commerce.plot_w_m /
gap_m (null until set through the API)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0071"                                               # this migration
down_revision: Union[str, None] = "0070"                             # after asset_opaque_box
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.estate_plot (
      id text PRIMARY KEY,
      commerce text NOT NULL REFERENCES game.estate_commerce(id) ON DELETE CASCADE,
      square_id text NOT NULL,
      street jsonb NOT NULL,
      no integer NOT NULL,
      side integer NOT NULL,
      lat double precision NOT NULL,
      lon double precision NOT NULL,
      rot_deg double precision NOT NULL,
      w_m double precision NOT NULL,
      building text REFERENCES game.estate_building(id) ON DELETE SET NULL,
      UNIQUE (commerce, square_id))""")                              # 市府路12 once per area; a torn-down building frees its squares
    op.execute("ALTER TABLE game.estate_building ADD COLUMN address text")   # 市府路12_3; null = not on squares
    op.execute("ALTER TABLE game.estate_commerce ADD COLUMN plot_w_m double precision, ADD COLUMN gap_m double precision")   # set via the API


def downgrade() -> None:
    op.execute("DROP TABLE game.estate_plot")
    op.execute("ALTER TABLE game.estate_building DROP COLUMN address")
    op.execute("ALTER TABLE game.estate_commerce DROP COLUMN plot_w_m, DROP COLUMN gap_m")
