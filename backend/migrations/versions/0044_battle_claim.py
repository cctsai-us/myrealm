"""戰利品要領取 + 女僕能力公式 (owner 12-02).
- claim_until / claimed_at: a won fight's coins, gems and bundles must be collected before claim_until (fixed when
  the fight ends: ends_at + battle_rules.claim_minutes; NULL = no deadline); claimed_at = when 領取 was pressed.
  Fights credited before this change count as claimed (their rewards are already paid out).
- me_after / foe_after: each maid's four stats after the game (battle_rules.stat_formula), decided on Go! and
  stored on the server only; never sent before the fight ends. NULL for a rift (her era.json stats never change).

Revision ID: 0044
Revises: 0043
"""
from alembic import op                                               # DDL

revision, down_revision = "0044", "0043"                             # after friends
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.battle ADD COLUMN claim_until bigint")   # unix ms; NULL = no deadline
    op.execute("ALTER TABLE game.battle ADD COLUMN claimed_at bigint")    # unix ms; NULL = not collected
    op.execute("ALTER TABLE game.battle ADD COLUMN me_after jsonb")       # my maid's 4 stats after the game
    op.execute("ALTER TABLE game.battle ADD COLUMN foe_after jsonb")      # the foe maid's 4 stats after (NULL: a rift)
    op.execute("UPDATE game.battle SET claimed_at = credited_at WHERE credited_at IS NOT NULL")   # old fights: paid out already
    op.execute("CREATE INDEX ix_battle_unclaimed ON game.battle (player_id, ends_at DESC) "
               "WHERE claimed_at IS NULL AND kind = 'attack'")            # 我的戰場's list


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_battle_unclaimed")
    for c in ("foe_after", "me_after", "claimed_at", "claim_until"):
        op.execute(f"ALTER TABLE game.battle DROP COLUMN {c}")
