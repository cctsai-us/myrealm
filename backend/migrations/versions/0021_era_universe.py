"""game.era gets universe (jsonb, templates/era.json universe: race, maid.traits_pool, rift.traits_pool, figure,
weapon); dress_code goes away (owner 11-27: no dress_code)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0021"                                               # this migration
down_revision: Union[str, None] = "0020"                             # after maid.data
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.era ADD COLUMN universe jsonb NOT NULL DEFAULT '{}'::jsonb")   # the era's universe
    op.execute("ALTER TABLE game.era DROP COLUMN dress_code")        # owner: there is no dress_code


def downgrade() -> None:
    op.execute("ALTER TABLE game.era ADD COLUMN dress_code jsonb NOT NULL DEFAULT '{}'::jsonb")   # back, empty
    op.execute("ALTER TABLE game.era DROP COLUMN universe")          # universe and its data go
