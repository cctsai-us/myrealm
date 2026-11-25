"""Candidate rerolls (owner 2026-11-22: up to 3 rerolls, 4 sets in all): game.maid_candidate_set.roll_no (1 = first
roll), unique per player, and a new status 'rerolled' for sets replaced by a reroll. The limit itself is the setting
maid_reroll_max (seeded through the admin API), not a constant.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid_candidate_set ADD COLUMN roll_no smallint NOT NULL DEFAULT 1")   # existing sets: 1st
    op.execute("ALTER TABLE game.maid_candidate_set ADD CONSTRAINT ck_maid_candidate_set_roll_no CHECK (roll_no >= 1)")
    op.execute("ALTER TABLE game.maid_candidate_set ADD CONSTRAINT uq_maid_candidate_set_player_id_roll_no "
               "UNIQUE (player_id, roll_no)")                       # two rerolls at once: one wins
    op.execute("ALTER TABLE game.maid_candidate_set DROP CONSTRAINT ck_maid_candidate_set_status")
    op.execute("ALTER TABLE game.maid_candidate_set ADD CONSTRAINT ck_maid_candidate_set_status "
               "CHECK (status IN ('open', 'chosen', 'rerolled'))")


def downgrade() -> None:
    op.execute("DELETE FROM game.maid_candidate_set WHERE status = 'rerolled'")   # their candidates cascade
    op.execute("ALTER TABLE game.maid_candidate_set DROP CONSTRAINT ck_maid_candidate_set_status")
    op.execute("ALTER TABLE game.maid_candidate_set ADD CONSTRAINT ck_maid_candidate_set_status "
               "CHECK (status IN ('open', 'chosen'))")
    op.execute("ALTER TABLE game.maid_candidate_set DROP CONSTRAINT uq_maid_candidate_set_player_id_roll_no")
    op.execute("ALTER TABLE game.maid_candidate_set DROP CONSTRAINT ck_maid_candidate_set_roll_no")
    op.execute("ALTER TABLE game.maid_candidate_set DROP COLUMN roll_no")
