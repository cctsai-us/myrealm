"""game.asset.outfit_code (owner 11-29: team shots are picked by outfit, not by maid).
The game.outfit code she wears on this picture ('casual' = her own casual clothes); NULL = not known (old pictures)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0033"                                               # this migration
down_revision: Union[str, None] = "0032"                             # after asset.outfit_kind
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN outfit_code text")  # not an FK: 'casual' is not an outfit row; outfits can be deleted
    op.execute("CREATE INDEX ix_asset_outfit_code ON game.asset (outfit_code) WHERE outfit_code IS NOT NULL")   # who wears this outfit


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_asset_outfit_code")
    op.execute("ALTER TABLE game.asset DROP COLUMN outfit_code")
