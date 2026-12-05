"""Owner 12-04: one pool per role (non-era maids, regular maids, rifts), no picture sets: every player's era set is 1.
Data only; game.player_era.k stays (the owner: do not change the schema). Pictures of sets 2-5 are deleted through
DELETE /admin/assets/sets?keep=1 (rows + files), not here.

Revision ID: 0061
Revises: 0060
"""
from alembic import op                                               # DDL / data

revision, down_revision = "0061", "0060"                             # after 0060_team_character_ids
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("UPDATE game.player_era SET k = 1 WHERE k <> 1")      # dev 12-04: 2 players (k=2, k=4) move to set 1


def downgrade() -> None:
    pass                                                             # the old draws are not kept: nothing to undo
