"""Maid life (owner 12-01): NPC players; a player's own maids (copied from a source maid, hired, paid daily, trained,
leaving); offers to hire after a won event.

Revision ID: 0039
Revises: 0038
"""
from alembic import op                                               # DDL

revision, down_revision = "0039", "0038"                             # after the vaults
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ADD COLUMN kind text NOT NULL DEFAULT 'human', "
               "ADD CONSTRAINT ck_player_kind CHECK (kind IN ('human', 'npc'))")          # NPC players are players
    op.execute("CREATE INDEX ix_player_kind ON game.player (kind)")                        # the NPC worker's list
    op.execute("""ALTER TABLE game.maid
          ADD COLUMN source_id   text,                -- era.json id she was copied from (starter / era maid / figure)
          ADD COLUMN hired_at    bigint,              -- unix ms she joined this player
          ADD COLUMN paid_day    integer,             -- last day (yyyymmdd, Asia/Taipei) her wage was settled
          ADD COLUMN unpaid_days smallint NOT NULL DEFAULT 0,   -- days in a row the wallet could not pay
          ADD COLUMN training_to smallint,            -- level she is training for; NULL = not in class
          ADD COLUMN training_until bigint,           -- unix ms the class ends
          ADD COLUMN left_at     bigint,              -- unix ms she left; NULL = still with the player
          ADD COLUMN left_reason text,                -- unpaid / recruited (later)
          ADD CONSTRAINT ck_maid_unpaid CHECK (unpaid_days >= 0),
          ADD CONSTRAINT ck_maid_left_reason CHECK (left_reason IS NULL OR left_reason IN ('unpaid', 'recruited'))""")
    op.execute("CREATE UNIQUE INDEX uq_maid_player_id_source_id ON game.maid (player_id, source_id) "
               "WHERE source_id IS NOT NULL AND left_at IS NULL")                          # one copy of a maid per player at a time
    op.execute("""CREATE TABLE game.maid_offer (
          id          uuid PRIMARY KEY,
          player_id   uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,
          battle_id   uuid NOT NULL REFERENCES game.battle(id) ON DELETE CASCADE,   -- the won fight that brought her
          era_code    text NOT NULL,
          kind        text NOT NULL CHECK (kind IN ('commoner', 'famous')),      -- event maid / figure maid (ck_maid_kind words)
          source_id   text NOT NULL,                                             -- her era.json id (maid id / figure id)
          expires_at  bigint NOT NULL,
          status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'hired', 'declined', 'expired')),
          maid_id     uuid REFERENCES game.maid(id) ON DELETE SET NULL,          -- the maid made when hired
          created_at  bigint NOT NULL DEFAULT (extract(epoch from now()) * 1000)::bigint,
          CONSTRAINT uq_maid_offer_battle_id UNIQUE (battle_id))""")               # at most one offer per fight
    op.execute("CREATE INDEX ix_maid_offer_player_id_status ON game.maid_offer (player_id, status)")


def downgrade() -> None:
    op.execute("DROP TABLE game.maid_offer")
    op.execute("DROP INDEX game.uq_maid_player_id_source_id")
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_left_reason, DROP CONSTRAINT ck_maid_unpaid, "
               "DROP COLUMN left_reason, DROP COLUMN left_at, DROP COLUMN training_until, DROP COLUMN training_to, "
               "DROP COLUMN unpaid_days, DROP COLUMN paid_day, DROP COLUMN hired_at, DROP COLUMN source_id")
    op.execute("DROP INDEX game.ix_player_kind")
    op.execute("ALTER TABLE game.player DROP CONSTRAINT ck_player_kind, DROP COLUMN kind")
