"""game.outfit kind + names (owner 11-29: admin assets page, 3rd tab "Outfits" with 1) uniforms 2) battle suits).
kind = uniform / battle_suit / casual (pictures made with an outfit get that clothing class); names = {en, ja, zh_tw, zh_cn}."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0031"                                               # this migration
down_revision: Union[str, None] = "0030"                             # after player nickname
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.outfit ADD COLUMN kind text NOT NULL DEFAULT 'uniform'")   # every outfit so far is a uniform
    op.execute("ALTER TABLE game.outfit ADD CONSTRAINT ck_outfit_kind CHECK (kind IN ('uniform', 'battle_suit', 'casual'))")
    op.execute("ALTER TABLE game.outfit ADD COLUMN names jsonb NOT NULL DEFAULT '{}'::jsonb")   # 4 languages


def downgrade() -> None:
    op.execute("ALTER TABLE game.outfit DROP COLUMN names")
    op.execute("ALTER TABLE game.outfit DROP CONSTRAINT ck_outfit_kind")
    op.execute("ALTER TABLE game.outfit DROP COLUMN kind")
