"""A player's own maids carry their era, and reg-maids their era.json site and event (owner 12-01): era_site /
era_event hold the 12-letter ids the game uses (battles, vaults, offers); ck_maid_era_place allows a player's copy
(source_id set) to have era_id without game.site / game.event rows.

Revision ID: 0040
Revises: 0039
"""
from alembic import op                                               # DDL

revision, down_revision = "0040", "0039"                             # after maid life
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid ADD COLUMN era_site text, ADD COLUMN era_event text")   # era.json site / event ids
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")                     # the 0024 rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL                                                        -- not an era maid
        OR (player_id IS NULL AND site_id IS NULL AND event_id IS NULL)       -- made ahead, not assigned yet
        OR (player_id IS NOT NULL AND figure_id IS NULL
            AND site_id IS NOT NULL AND event_id IS NOT NULL)                 -- the old assignment
        OR (player_id IS NOT NULL AND figure_id IS NOT NULL
            AND site_id IS NULL AND event_id IS NULL)                         -- a figure maid
        OR (player_id IS NOT NULL AND source_id IS NOT NULL))""")             # a player's own maid (0039 copies)
    op.execute("CREATE INDEX ix_maid_player_id_era_event ON game.maid (player_id, era_event)")   # her maids of one event


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_maid_player_id_era_event")
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL
        OR (player_id IS NULL AND site_id IS NULL AND event_id IS NULL)
        OR (player_id IS NOT NULL AND figure_id IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL)
        OR (player_id IS NOT NULL AND figure_id IS NOT NULL AND site_id IS NULL AND event_id IS NULL))""")
    op.execute("ALTER TABLE game.maid DROP COLUMN era_event, DROP COLUMN era_site")
