"""game.player.nickname + picture_url (owner 11-29: the 出擊 title shows the other player's small round headshot and
nickname; "if players dont change, use a random seed [xxx9999] 3 letters and 4 numbers, random. lower case")."""
from typing import Union

from alembic import op

revision: str = "0030"
down_revision: Union[str, None] = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ADD COLUMN nickname text")      # chosen by the player, else a random xxx9999
    op.execute("ALTER TABLE game.player ADD COLUMN picture_url text")   # sign-in provider's profile picture (LINE "picture")
    op.execute("CREATE UNIQUE INDEX uq_player_nickname ON game.player (nickname) WHERE nickname IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX game.uq_player_nickname")
    op.execute("ALTER TABLE game.player DROP COLUMN picture_url")
    op.execute("ALTER TABLE game.player DROP COLUMN nickname")
