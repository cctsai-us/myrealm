"""搜寶照出擊做 (owner 12-02): no event vaults — a player has one vault, the wallet (ledger kind coin). A raid
steals from the victim's wallet; the game picks the victim (friends weighted, raid_rules.victim_weights).
- game.battle.vault_id -> victim_id (the player robbed); the cooldown is read from the raids on that player.
- game.vault_txn and game.vault are dropped (dev: 0 rows, checked 12-02).

Revision ID: 0045
Revises: 0044
"""
from alembic import op                                               # DDL

revision, down_revision = "0045", "0044"                             # after 領取
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.battle DROP COLUMN vault_id")       # its FK goes with it
    op.execute("ALTER TABLE game.battle ADD COLUMN victim_id uuid REFERENCES game.player(id) ON DELETE SET NULL")   # who a raid robs
    op.execute("CREATE INDEX ix_battle_victim ON game.battle (victim_id, ends_at DESC) WHERE kind = 'raid'")   # cooldown + 被搜寶 alerts
    op.execute("DROP TABLE game.vault_txn")                          # event vaults are gone
    op.execute("DROP TABLE game.vault")


def downgrade() -> None:
    raise NotImplementedError("event vaults were removed on purpose (owner 12-02)")   # 0038 holds their old shape
