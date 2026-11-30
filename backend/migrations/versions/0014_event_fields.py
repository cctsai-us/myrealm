"""Event fields follow the updated site.json (owner 2026-11-26): mission_cost -> mission_fee, victims -> risks
([{text {zh, status}, character_ids}]). Pages stay JSONB on the event row; their new shape (kind rift, scene object,
text status) needs no schema change.

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-26
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0013

revision: str = "0014"                                               # this migration
down_revision: Union[str, None] = "0013"                             # after the era tables
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.event RENAME COLUMN mission_cost TO mission_fee")   # site.json name
    op.execute("ALTER TABLE game.event RENAME CONSTRAINT ck_event_mission_cost TO ck_event_mission_fee")   # same check
    op.execute("ALTER TABLE game.event RENAME COLUMN victims TO risks")   # what the maid must prevent


def downgrade() -> None:
    op.execute("ALTER TABLE game.event RENAME COLUMN risks TO victims")
    op.execute("ALTER TABLE game.event RENAME CONSTRAINT ck_event_mission_fee TO ck_event_mission_cost")
    op.execute("ALTER TABLE game.event RENAME COLUMN mission_fee TO mission_cost")
