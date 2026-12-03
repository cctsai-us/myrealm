"""Event vaults (owner 12-01): coins won in an event's battles, and coins stolen there, stay in that event (one vault
per player per event); a raid steals from them; the player collects them into the wallet (game.point_txn coin), where
they are safe. game.vault_txn is the vault's own append-only ledger (idempotent keys). game.battle gets kind
(attack / raid) and, for a raid, the vault it targets."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0038"                                               # this migration
down_revision: Union[str, None] = "0036"                             # the current head (0037 battle -> 0036 variant names)
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.vault (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- whose
        era_code text NOT NULL,                                      -- era.json code
        event_id text NOT NULL,                                      -- era.json event id (12 letters)
        coins bigint NOT NULL DEFAULT 0 CHECK (coins >= 0),          -- what is in it now (= sum of its vault_txn)
        last_raided_at bigint,                                       -- unix ms of the last theft (cooldown)
        created_at bigint NOT NULL DEFAULT sys.now_ms(),             -- unix ms (0001)
        updated_at bigint NOT NULL DEFAULT sys.now_ms(),             -- unix ms
        UNIQUE (player_id, era_code, event_id))""")                  # one vault per player per event
    op.execute("""CREATE TABLE game.vault_txn (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app
        vault_id uuid NOT NULL REFERENCES game.vault(id) ON DELETE CASCADE,     -- which vault
        delta bigint NOT NULL CHECK (delta <> 0),                    -- + in / - out
        balance_after bigint NOT NULL CHECK (balance_after >= 0),    -- never below 0
        reason text NOT NULL,                                        -- battle_reward / battle_bundle / stolen / robbed / collect
        idem_key text NOT NULL,                                      -- a retry writes nothing new
        at bigint NOT NULL DEFAULT sys.now_ms(),                     -- unix ms
        UNIQUE (vault_id, idem_key))""")
    op.execute("CREATE INDEX ix_vault_txn_vault_at ON game.vault_txn (vault_id, at DESC)")          # a vault's history
    op.execute("CREATE INDEX ix_vault_coins ON game.vault (coins DESC) WHERE coins > 0")             # raid targets
    op.execute("ALTER TABLE game.battle ADD COLUMN kind text NOT NULL DEFAULT 'attack'")            # attack / raid
    op.execute("ALTER TABLE game.battle ADD COLUMN vault_id uuid REFERENCES game.vault(id) ON DELETE SET NULL")   # a raid's target
    op.execute("ALTER TABLE game.battle ADD COLUMN stolen bigint NOT NULL DEFAULT 0")              # coins taken (raid won)


def downgrade() -> None:
    op.execute("ALTER TABLE game.battle DROP COLUMN stolen")
    op.execute("ALTER TABLE game.battle DROP COLUMN vault_id")
    op.execute("ALTER TABLE game.battle DROP COLUMN kind")
    op.execute("DROP TABLE game.vault_txn")
    op.execute("DROP TABLE game.vault")
