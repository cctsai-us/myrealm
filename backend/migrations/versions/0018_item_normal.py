"""Everyday era clothes as items; 8-letter sids; every maid tied to a player + era (CC 2026-11-27).

- game.item: kind 'normal', users 'man' (era.json outfit.normal).
- game.era / game.site / game.event: sid, 8 random letters (A-Z, a-z), unique, made by sys.new_sid() on insert.
- game.maid: player_id, site_id; a regular era maid has site + Event, a figure maid neither (checked for new rows);
  one maid per player + Event and per player + era + figure (was: one per Event in the whole game).

Revision ID: 0018
Revises: 0017
Create Date: 2026-11-27
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0017

revision: str = "0018"                                               # this migration
down_revision: Union[str, None] = "0017"                             # after maid.event_id
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

SID_TABLES = ("era", "site", "event")                                # tables that get an 8-letter sid


def _checks(kinds: str, users: str) -> None:                         # replace the two checks of game.item
    op.execute("ALTER TABLE game.item DROP CONSTRAINT ck_item_kind, DROP CONSTRAINT ck_item_users")
    op.execute(f"ALTER TABLE game.item ADD CONSTRAINT ck_item_kind CHECK (kind IN ({kinds})), "
               f"ADD CONSTRAINT ck_item_users CHECK (users <@ ARRAY[{users}])")


def upgrade() -> None:
    _checks("'weapon', 'battle_suit', 'special_move', 'normal'", "'maid', 'bandit', 'man'")   # + everyday clothes
    op.execute("""
        CREATE FUNCTION sys.new_sid(tbl regclass) RETURNS text LANGUAGE plpgsql VOLATILE AS $$
        DECLARE s text; hit boolean;                                 -- candidate, already used?
        BEGIN
          LOOP                                                       -- draw again on a clash
            SELECT string_agg(substr('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
                                     1 + floor(random() * 52)::int, 1), '') INTO s FROM generate_series(1, 8);
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM %s WHERE sid = $1)', tbl) INTO hit USING s;
            IF NOT hit THEN RETURN s; END IF;
          END LOOP;
        END $$
        """)
    for t in SID_TABLES:                                             # era, site, event
        op.execute(f"ALTER TABLE game.{t} ADD COLUMN sid text")      # empty first
        op.execute(f"UPDATE game.{t} SET sid = sys.new_sid('game.{t}')")   # backfill existing rows
        op.execute(f"ALTER TABLE game.{t} ALTER COLUMN sid SET NOT NULL, "
                   f"ALTER COLUMN sid SET DEFAULT sys.new_sid('game.{t}'), "   # every new row gets one
                   f"ADD CONSTRAINT uq_{t}_sid UNIQUE (sid), "
                   f"ADD CONSTRAINT ck_{t}_sid CHECK (sid ~ '^[A-Za-z]{{8}}$')")
    op.execute("""
        ALTER TABLE game.maid
          ADD COLUMN player_id uuid,                                 -- her player
          ADD COLUMN site_id uuid,                                   -- a regular era maid: her site
          ADD CONSTRAINT fk_maid_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          ADD CONSTRAINT fk_maid_site_id_site FOREIGN KEY (site_id) REFERENCES game.site (id) ON DELETE RESTRICT,
          ADD CONSTRAINT ck_maid_era_place CHECK (era_id IS NULL OR player_id IS NOT NULL AND (
            (famous_code IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL) OR
            (famous_code IS NOT NULL AND site_id IS NULL AND event_id IS NULL))) NOT VALID
        """)                                                         # NOT VALID: rows made before are not checked
    op.execute("DROP INDEX game.uq_maid_event_id")                   # was: one maid per Event, whole game
    op.execute("CREATE UNIQUE INDEX uq_maid_player_id_event_id ON game.maid (player_id, event_id) "
               "WHERE event_id IS NOT NULL")                         # one per player + Event
    op.execute("CREATE UNIQUE INDEX uq_maid_player_id_era_id_famous_code ON game.maid (player_id, era_id, famous_code) "
               "WHERE famous_code IS NOT NULL AND player_id IS NOT NULL")   # one per player + era + figure
    op.execute("CREATE INDEX ix_maid_player_id ON game.maid (player_id)")   # a player's maids


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_maid_player_id")
    op.execute("DROP INDEX game.uq_maid_player_id_era_id_famous_code")
    op.execute("DROP INDEX game.uq_maid_player_id_event_id")
    op.execute("CREATE UNIQUE INDEX uq_maid_event_id ON game.maid (event_id) WHERE event_id IS NOT NULL")   # fails if a
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place, DROP COLUMN site_id, DROP COLUMN player_id")
    for t in SID_TABLES:                                             # Event has 2 players' maids: remove them first
        op.execute(f"ALTER TABLE game.{t} DROP COLUMN sid")
    op.execute("DROP FUNCTION sys.new_sid(regclass)")
    _checks("'weapon', 'battle_suit', 'special_move'", "'maid', 'bandit'")   # rows of the new kind must go first
