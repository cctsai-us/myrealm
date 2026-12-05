"""game.asset.opaque_box (owner 12-05): where the picture is not transparent, as shares of its width / height
[x0, y0, x1, y1]; scenes size figures by it (2 people never overlap). NULL = not measured yet."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0070"                                               # this migration
down_revision: Union[str, None] = "0069"                             # after maid_log
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN opaque_box jsonb")   # [x0, y0, x1, y1], 0..1; NULL = not measured


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP COLUMN opaque_box")      # the measurements go with it
