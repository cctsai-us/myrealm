"""game.asset.outfit_kind (owner 11-29: the maids list shows uniform / casual / battle-suit / poses counts).
casual / uniform / battle_suit, NULL = not known (old outfit pictures made from free text)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0032"                                               # this migration
down_revision: Union[str, None] = "0031"                             # after outfit kind + names
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN outfit_kind text")  # NULL = not known
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT ck_asset_outfit_kind CHECK (outfit_kind IS NULL OR outfit_kind IN ('casual', 'uniform', 'battle_suit'))")


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_outfit_kind")
    op.execute("ALTER TABLE game.asset DROP COLUMN outfit_kind")
