"""PBL (points, badges, leaderboards). Point kinds, badges and leaderboard definitions are catalog data seeded through
the admin API. game.point_txn is an append-only ledger: the trigger game.point_txn_guard refuses UPDATE and TRUNCATE,
and DELETE unless the player is gone (cascade when a player is deleted). game.point_balance (view) sums it.
Leaderboards are computed from the ledger for the current period; past periods can be frozen in leaderboard_snapshot.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.point_kind (
          key text NOT NULL,                                         -- e.g. funds, knowledge, renown
          name text NOT NULL,
          note text,
          active boolean NOT NULL DEFAULT true,
          sort integer NOT NULL DEFAULT 0,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_point_kind PRIMARY KEY (key),
          CONSTRAINT ck_point_kind_key CHECK (key ~ '^[a-z][a-z0-9_]{0,63}$')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.point_txn (
          id uuid NOT NULL,
          player_id uuid NOT NULL,
          kind text NOT NULL,
          delta integer NOT NULL,                                    -- + earned, - spent
          balance_after bigint NOT NULL,                             -- balance of this kind after this row
          reason text NOT NULL,
          idem_key text,                                             -- same key twice for a player: stored once
          at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_point_txn PRIMARY KEY (id),
          CONSTRAINT fk_point_txn_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_point_txn_kind_point_kind FOREIGN KEY (kind) REFERENCES game.point_kind (key),
          CONSTRAINT ck_point_txn_delta CHECK (delta <> 0),
          CONSTRAINT ck_point_txn_balance_after CHECK (balance_after >= 0),
          CONSTRAINT ck_point_txn_reason CHECK (length(reason) BETWEEN 1 AND 200),
          CONSTRAINT ck_point_txn_idem_key CHECK (length(idem_key) BETWEEN 1 AND 200)
        )
        """
    )
    op.execute("CREATE INDEX ix_point_txn_player_id_kind_at ON game.point_txn (player_id, kind, at)")
    op.execute("CREATE INDEX ix_point_txn_kind_at ON game.point_txn (kind, at)")
    op.execute("CREATE UNIQUE INDEX uq_point_txn_player_id_idem_key ON game.point_txn (player_id, idem_key) "
               "WHERE idem_key IS NOT NULL")
    op.execute(
        """
        CREATE FUNCTION game.point_txn_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_OP = 'DELETE' AND NOT EXISTS (SELECT 1 FROM game.player WHERE id = OLD.player_id) THEN
            RETURN OLD;                                              -- cascade from a deleted player
          END IF;
          RAISE EXCEPTION 'game.point_txn is append-only (%)', TG_OP USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    op.execute("CREATE TRIGGER point_txn_guard_row BEFORE UPDATE OR DELETE ON game.point_txn "
               "FOR EACH ROW EXECUTE FUNCTION game.point_txn_guard()")
    op.execute("CREATE TRIGGER point_txn_guard_truncate BEFORE TRUNCATE ON game.point_txn "
               "FOR EACH STATEMENT EXECUTE FUNCTION game.point_txn_guard()")
    op.execute(
        """
        CREATE VIEW game.point_balance AS
        SELECT player_id, kind, sum(delta)::bigint AS balance, count(*) AS txns, max(at) AS last_at
        FROM game.point_txn GROUP BY player_id, kind
        """
    )
    op.execute(
        """
        CREATE TABLE game.badge (
          id uuid NOT NULL,
          key text NOT NULL,
          name text NOT NULL,
          description text,
          icon_path text,                                            -- icon on the asset disk
          active boolean NOT NULL DEFAULT true,
          sort integer NOT NULL DEFAULT 0,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_badge PRIMARY KEY (id),
          CONSTRAINT uq_badge_key UNIQUE (key),
          CONSTRAINT ck_badge_key CHECK (key ~ '^[a-z][a-z0-9_]{0,63}$')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.player_badge (
          player_id uuid NOT NULL,
          badge_id uuid NOT NULL,
          earned_at bigint NOT NULL DEFAULT sys.now_ms(),
          reason text,
          awarded_by text NOT NULL DEFAULT 'system',                 -- system, admin
          CONSTRAINT pk_player_badge PRIMARY KEY (player_id, badge_id),
          CONSTRAINT fk_player_badge_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_player_badge_badge_id_badge FOREIGN KEY (badge_id) REFERENCES game.badge (id),
          CONSTRAINT ck_player_badge_awarded_by CHECK (awarded_by IN ('system', 'admin'))
        )
        """
    )
    op.execute("CREATE INDEX ix_player_badge_badge_id ON game.player_badge (badge_id)")
    op.execute(
        """
        CREATE TABLE game.leaderboard (
          id uuid NOT NULL,
          key text NOT NULL,
          name text NOT NULL,
          description text,
          point_kind text NOT NULL,                                  -- ranks points of this kind earned in the period
          periods text[] NOT NULL,                                   -- subset of weekly, monthly, all_time
          tz text NOT NULL,                                          -- IANA zone for period boundaries
          size integer NOT NULL DEFAULT 100,                         -- rows shown
          active boolean NOT NULL DEFAULT true,
          sort integer NOT NULL DEFAULT 0,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_leaderboard PRIMARY KEY (id),
          CONSTRAINT uq_leaderboard_key UNIQUE (key),
          CONSTRAINT fk_leaderboard_point_kind_point_kind FOREIGN KEY (point_kind) REFERENCES game.point_kind (key),
          CONSTRAINT ck_leaderboard_key CHECK (key ~ '^[a-z][a-z0-9_]{0,63}$'),
          CONSTRAINT ck_leaderboard_periods CHECK (cardinality(periods) >= 1
            AND periods <@ ARRAY['weekly', 'monthly', 'all_time']::text[]),
          CONSTRAINT ck_leaderboard_size CHECK (size BETWEEN 1 AND 1000)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.leaderboard_snapshot (
          id uuid NOT NULL,
          leaderboard_id uuid NOT NULL,
          period text NOT NULL,                                      -- weekly, monthly, all_time
          period_key text NOT NULL,                                  -- 2026-W47, 2026-11, all
          starts_at bigint NOT NULL,
          ends_at bigint NOT NULL,
          rows jsonb NOT NULL,                                       -- [{rank, player_id, score, mansion_name}]
          taken_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_leaderboard_snapshot PRIMARY KEY (id),
          CONSTRAINT fk_leaderboard_snapshot_leaderboard_id_leaderboard FOREIGN KEY (leaderboard_id) REFERENCES game.leaderboard (id) ON DELETE CASCADE,
          CONSTRAINT uq_leaderboard_snapshot_leaderboard_id_period_period_key UNIQUE (leaderboard_id, period, period_key),
          CONSTRAINT ck_leaderboard_snapshot_period CHECK (period IN ('weekly', 'monthly', 'all_time'))
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE game.leaderboard_snapshot")
    op.execute("DROP TABLE game.leaderboard")
    op.execute("DROP TABLE game.player_badge")
    op.execute("DROP TABLE game.badge")
    op.execute("DROP VIEW game.point_balance")
    op.execute("DROP TABLE game.point_txn")
    op.execute("DROP FUNCTION game.point_txn_guard()")
    op.execute("DROP TABLE game.point_kind")
