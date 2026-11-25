"""Members on top of game.player: game.member (status, locale, notification preferences), game.member_consent
(append-only consent history) and game.player_event (login and behavior log, doc/proposal_events.md).
Never stores ID numbers, address, phone, income, health, religion, politics or IP (CLAUDE.md).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.member (
          player_id uuid NOT NULL,                                   -- one member per player
          status text NOT NULL DEFAULT 'active',                     -- active, suspended, left
          joined_at bigint NOT NULL DEFAULT sys.now_ms(),            -- unix ms
          last_active_at bigint,                                     -- unix ms of the last login (fresh LINE token)
          locale text NOT NULL DEFAULT 'zh-TW',                      -- BCP 47 tag
          notify_push boolean NOT NULL DEFAULT true,                 -- maid may push messages
          quiet_from_min smallint,                                   -- quiet hours start, minute of the day
          quiet_to_min smallint,                                     -- quiet hours end, minute of the day
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_member PRIMARY KEY (player_id),
          CONSTRAINT fk_member_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_member_status CHECK (status IN ('active', 'suspended', 'left')),
          CONSTRAINT ck_member_locale CHECK (locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'),
          CONSTRAINT ck_member_quiet_from_min CHECK (quiet_from_min BETWEEN 0 AND 1439),
          CONSTRAINT ck_member_quiet_to_min CHECK (quiet_to_min BETWEEN 0 AND 1439)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.member_consent (
          id uuid NOT NULL,                                          -- uuid7 from the app
          player_id uuid NOT NULL,
          kind text NOT NULL,                                        -- e.g. terms, privacy, push (free text)
          version text NOT NULL,                                     -- version of the text agreed to
          granted boolean NOT NULL,                                  -- false = withdrawn
          at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_member_consent PRIMARY KEY (id),
          CONSTRAINT fk_member_consent_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_member_consent_kind CHECK (length(kind) BETWEEN 1 AND 64),
          CONSTRAINT ck_member_consent_version CHECK (length(version) BETWEEN 1 AND 64)
        )
        """
    )
    op.execute("CREATE INDEX ix_member_consent_player_id_kind_at ON game.member_consent (player_id, kind, at)")
    op.execute(
        """
        CREATE TABLE game.player_event (
          id uuid NOT NULL,                                          -- uuid7 from the app (time-ordered)
          player_id uuid NOT NULL,
          kind text NOT NULL,                                        -- login, page_view, app_open ... (free text)
          at bigint NOT NULL DEFAULT sys.now_ms(),
          detail jsonb NOT NULL DEFAULT '{}'::jsonb,                 -- small facts, <= 4 KB
          CONSTRAINT pk_player_event PRIMARY KEY (id),
          CONSTRAINT fk_player_event_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT ck_player_event_kind CHECK (length(kind) BETWEEN 1 AND 64),
          CONSTRAINT ck_player_event_detail_size CHECK (octet_length(detail::text) <= 4096)
        )
        """
    )
    op.execute("CREATE INDEX ix_player_event_player_id_at ON game.player_event (player_id, at)")
    op.execute("CREATE INDEX ix_player_event_kind_at ON game.player_event (kind, at)")


def downgrade() -> None:
    op.execute("DROP TABLE game.player_event")
    op.execute("DROP TABLE game.member_consent")
    op.execute("DROP TABLE game.member")
