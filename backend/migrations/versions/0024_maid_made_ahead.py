"""ck_maid_era_place (0018): a maid with an era had to have a player. Maids are now made ahead (owner 11-28, 33rd
note): era set, no player, no site, no Event until she is assigned. Once assigned, the old rule still holds."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0024"                                               # this migration
down_revision: Union[str, None] = "0023"                             # after rift_member / figure data
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the 0018 rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL                                                       -- not an era maid
        OR (player_id IS NULL AND site_id IS NULL AND event_id IS NULL)      -- made ahead, not assigned yet
        OR (player_id IS NOT NULL AND figure_id IS NULL
            AND site_id IS NOT NULL AND event_id IS NOT NULL)                -- an assigned regular maid
        OR (player_id IS NOT NULL AND figure_id IS NOT NULL
            AND site_id IS NULL AND event_id IS NULL))""")                   # an assigned figure maid


def downgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the new rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (era_id IS NULL OR player_id IS NOT NULL AND (
        (figure_id IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL) OR
        (figure_id IS NOT NULL AND site_id IS NULL AND event_id IS NULL))) NOT VALID""")   # as 0018 left it (0020 renamed famous_code)
