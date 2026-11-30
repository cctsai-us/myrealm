"""A regular era maid belongs to one Event (CC 2026-11-26): maid.event_id, one maid per Event.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-26
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0016

revision: str = "0017"                                               # this migration
down_revision: Union[str, None] = "0016"                             # after the figure-generation tables
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute("""
        ALTER TABLE game.maid ADD COLUMN event_id uuid,              -- a regular era maid: her Event
          ADD CONSTRAINT fk_maid_event_id_event FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE RESTRICT
        """)
    op.execute("CREATE UNIQUE INDEX uq_maid_event_id ON game.maid (event_id) WHERE event_id IS NOT NULL")   # one maid per Event


def downgrade() -> None:
    op.execute("DROP INDEX game.uq_maid_event_id")
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT fk_maid_event_id_event, DROP COLUMN event_id")
