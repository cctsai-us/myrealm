"""Schemas sys + game, sys.now_ms(), and game.player (one row per LINE user).

Every timestamp is a Unix timestamp in milliseconds (BIGINT, UTC), as yoii 0005.

Revision ID: 0001
Revises:
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS sys")                    # helper functions
    op.execute(                                                      # unix ms now, used by every *_at default
        "CREATE OR REPLACE FUNCTION sys.now_ms() RETURNS bigint LANGUAGE sql STABLE "
        "AS $$ SELECT (extract(epoch FROM clock_timestamp()) * 1000)::bigint $$"
    )
    op.execute("CREATE SCHEMA IF NOT EXISTS game")                   # game tables
    op.execute(
        """
        CREATE TABLE game.player (
          id uuid NOT NULL,                                          -- uuid7 from the app
          line_user_id text NOT NULL,                                -- LINE "sub"
          display_name text,                                         -- LINE name
          last_seen_at bigint,                                       -- unix ms
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_player PRIMARY KEY (id),
          CONSTRAINT uq_player_line_user_id UNIQUE (line_user_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS game.player")
    op.execute("DROP SCHEMA IF EXISTS game")                         # not CASCADE: never drop unknown tables
    op.execute("DROP FUNCTION IF EXISTS sys.now_ms()")
    op.execute("DROP SCHEMA IF EXISTS sys")
