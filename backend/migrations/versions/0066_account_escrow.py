"""game.account holder 'escrow' (owner 12-05): an Attack's payout is taken from the foe's wallet at Go! and held in an
escrow book (holder_id = the battle id) until the fight is settled: to me when I win and claim, back to the foe when I
lose or the claim deadline passes. Never the central bank (ledger rule B)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0066"                                               # this migration
down_revision: Union[str, None] = "0065"                             # after estate_commerce
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.account DROP CONSTRAINT account_holder_check")   # 0053: bank / player / maid
    op.execute("ALTER TABLE game.account ADD CONSTRAINT account_holder_check "
               "CHECK (holder IN ('bank', 'player', 'maid', 'escrow'))")          # escrow: holder_id = the battle id


def downgrade() -> None:
    op.execute("ALTER TABLE game.account DROP CONSTRAINT account_holder_check")
    op.execute("ALTER TABLE game.account ADD CONSTRAINT account_holder_check CHECK (holder IN ('bank', 'player', 'maid'))")
