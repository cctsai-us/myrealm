"""Chat with the maid in LINE: game.chat_message (every message in and out) and game.setting (editable key/value
data such as the maid's system prompt, seeded through the admin API, never in code).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.setting (
          key text NOT NULL,                                         -- e.g. maid_chat_system
          value jsonb NOT NULL,                                      -- any JSON (a prompt is a string)
          note text,
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_setting PRIMARY KEY (key)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.chat_message (
          id uuid NOT NULL,                                          -- uuid7 from the app
          player_id uuid NOT NULL,
          direction text NOT NULL,                                   -- in: player -> maid, out: maid -> player
          text text NOT NULL,
          status text NOT NULL DEFAULT 'stored',                     -- stored, sent, failed
          line_message_id text,                                      -- LINE's id of an incoming message
          error text,
          at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_chat_message PRIMARY KEY (id),
          CONSTRAINT fk_chat_message_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_chat_message_direction CHECK (direction IN ('in', 'out')),
          CONSTRAINT ck_chat_message_status CHECK (status IN ('stored', 'sent', 'failed'))
        )
        """
    )
    op.execute("CREATE INDEX ix_chat_message_player_id_at ON game.chat_message (player_id, at)")
    op.execute("CREATE UNIQUE INDEX uq_chat_message_line_message_id ON game.chat_message (line_message_id) "
               "WHERE line_message_id IS NOT NULL")                  # LINE may redeliver: store once


def downgrade() -> None:
    op.execute("DROP TABLE game.chat_message")
    op.execute("DROP TABLE game.setting")
