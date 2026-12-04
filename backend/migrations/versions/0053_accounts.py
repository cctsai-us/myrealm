"""帳本 (owner 12-04): the books of the central bank, every player and every maid, kept in sync. game.account = one book
per holder per point kind (every kind: coin, gem, spin, sortie, raid ...); game.entry = double entry, every transfer is
2 rows (one side -N, the other +N), so every kind sums to 0 across all accounts and the bank's minus is what it issued.
game.point_txn stays read-only (append-only, player only, never below 0): its rows are copied here, each with the bank
as the other side. Entries are never deleted, not even with a player, so the books always add up.

Revision ID: 0053
Revises: 0052
"""
from alembic import op                                               # DDL

revision, down_revision = "0053", "0052"                             # after 0052_shop_desc
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.account (                                  -- one book per holder per point kind
          id uuid PRIMARY KEY,                                       -- uuid7 from the app (backfill: gen_random_uuid)
          holder text NOT NULL CHECK (holder IN ('bank', 'player', 'maid')),   -- 央行 / 玩家 / 女僕
          holder_id uuid,                                            -- NULL = the bank
          kind text NOT NULL REFERENCES game.point_kind (key),       -- coin, gem, spin, sortie, raid ...
          balance bigint NOT NULL DEFAULT 0,                         -- kept in step with game.entry
          CONSTRAINT ck_account_bank CHECK ((holder = 'bank') = (holder_id IS NULL)),   -- only the bank has no holder id
          CONSTRAINT ck_account_balance CHECK (holder = 'bank' OR balance >= 0)        -- the bank may go below 0 (= issued)
        )
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_account ON game.account (holder, holder_id, kind) NULLS NOT DISTINCT")   # one bank book per kind
    op.execute(
        """
        CREATE TABLE game.entry (                                    -- double entry: every transfer = 2 rows
          id uuid PRIMARY KEY,                                       -- uuid7 from the app (backfill: gen_random_uuid)
          transfer_id uuid NOT NULL,                                 -- the two rows of one transfer
          account_id uuid NOT NULL REFERENCES game.account (id),     -- this side
          other_id uuid NOT NULL REFERENCES game.account (id),       -- the other side
          delta bigint NOT NULL CHECK (delta <> 0),                  -- + in, - out
          balance_after bigint NOT NULL,                             -- this side's balance right after
          reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 200),
          idem_key text CHECK (length(idem_key) BETWEEN 1 AND 200),  -- retry key
          ref text,                                                  -- order / battle / raid id
          at bigint NOT NULL                                         -- unix ms
        )
        """
    )
    op.execute("CREATE INDEX ix_entry_account_at ON game.entry (account_id, at)")      # one book's lines
    op.execute("CREATE INDEX ix_entry_transfer ON game.entry (transfer_id)")           # both sides of a transfer
    op.execute("CREATE UNIQUE INDEX uq_entry_account_idem ON game.entry (account_id, idem_key) WHERE idem_key IS NOT NULL")
    op.execute(
        """
        CREATE FUNCTION game.entry_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION 'game.entry is append-only (%)', TG_OP USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )                                                                # same idea as game.point_txn_guard (0007), no exception
    op.execute("CREATE TRIGGER entry_guard_row BEFORE UPDATE OR DELETE ON game.entry "
               "FOR EACH ROW EXECUTE FUNCTION game.entry_guard()")
    op.execute("CREATE TRIGGER entry_guard_truncate BEFORE TRUNCATE ON game.entry "
               "FOR EACH STATEMENT EXECUTE FUNCTION game.entry_guard()")
    # backfill 1: a bank book for every point kind, a player book for every (player, kind) in the old ledger
    op.execute("INSERT INTO game.account (id, holder, holder_id, kind) SELECT gen_random_uuid(), 'bank', NULL, key FROM game.point_kind")
    op.execute("INSERT INTO game.account (id, holder, holder_id, kind) "
               "SELECT gen_random_uuid(), 'player', player_id, kind FROM game.point_txn GROUP BY player_id, kind")
    # backfill 2: every point_txn row -> the player side (as it was) + the bank side (the opposite, its running balance)
    op.execute(
        """
        INSERT INTO game.entry (id, transfer_id, account_id, other_id, delta, balance_after, reason, idem_key, ref, at)
        SELECT gen_random_uuid(), t.id, p.id, b.id, t.delta, t.balance_after, t.reason, t.idem_key, NULL, t.at
        FROM game.point_txn t
        JOIN game.account p ON p.holder = 'player' AND p.holder_id = t.player_id AND p.kind = t.kind
        JOIN game.account b ON b.holder = 'bank' AND b.kind = t.kind
        """
    )
    op.execute(
        """
        INSERT INTO game.entry (id, transfer_id, account_id, other_id, delta, balance_after, reason, idem_key, ref, at)
        SELECT gen_random_uuid(), t.id, b.id, p.id, -t.delta,
               -sum(t.delta) OVER (PARTITION BY t.kind ORDER BY t.at, t.id),   -- the bank's balance after this row
               t.reason, NULL, NULL, t.at
        FROM game.point_txn t
        JOIN game.account p ON p.holder = 'player' AND p.holder_id = t.player_id AND p.kind = t.kind
        JOIN game.account b ON b.holder = 'bank' AND b.kind = t.kind
        """
    )
    # backfill 3: every book's balance = the sum of its entries
    op.execute("UPDATE game.account a SET balance = s.total FROM "
               "(SELECT account_id, sum(delta) AS total FROM game.entry GROUP BY account_id) s WHERE s.account_id = a.id")
    # check: every kind sums to 0, and each player book matches the old balance view; else the migration fails
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM game.account GROUP BY kind HAVING sum(balance) <> 0) THEN
            RAISE EXCEPTION 'books do not sum to 0';
          END IF;
          IF EXISTS (SELECT 1 FROM game.point_balance v
                     JOIN game.account a ON a.holder = 'player' AND a.holder_id = v.player_id AND a.kind = v.kind
                     WHERE a.balance <> v.balance) THEN
            RAISE EXCEPTION 'player books differ from game.point_balance';
          END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE game.entry")                              # triggers go with it
    op.execute("DROP FUNCTION game.entry_guard()")
    op.execute("DROP TABLE game.account")
