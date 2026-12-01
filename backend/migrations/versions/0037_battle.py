"""game.battle (owner 12-01): one row per sortie fight. The result is decided on Go! by controller/battle.py simulate()
(seeded, so it can be replayed); the screen plays its stamina timeline. Rewards are credited once, when it ends."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0037"                                               # this migration
down_revision: Union[str, None] = "0035"                             # after game.player_era (07 re-chains its 0036 after this, 12-01)
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.battle (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app (IdMixin)
        player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,   -- who attacked
        maid_id uuid NOT NULL REFERENCES game.maid(id) ON DELETE CASCADE,       -- the maid sent
        era_code text,                                               -- era.json code (NULL: from the slot, no event)
        event_id text,                                               -- era.json event id (12 letters)
        prefer text,                                                 -- the event's preferred stat (strength / intelligence / endurance)
        fee integer NOT NULL,                                        -- mission fee paid (coins)
        me jsonb NOT NULL,                                           -- my side as fought: name, pictures, four stats
        foe jsonb NOT NULL,                                          -- the foe: kind maid / rift, id, name, pictures, level, four stats
        seed bigint NOT NULL,                                        -- the random seed (replayable)
        won boolean NOT NULL,                                        -- my side won
        rounds smallint NOT NULL,                                    -- rounds fought (< max: someone fell early)
        timeline jsonb NOT NULL,                                     -- [[round, my stamina, foe stamina], ...]
        rewards jsonb NOT NULL,                                      -- {coin, gem, egg}
        bundles jsonb NOT NULL DEFAULT '[]'::jsonb,                  -- [{tier, kind, amount}] (win only)
        opened jsonb NOT NULL DEFAULT '[]'::jsonb,                   -- bundle indexes the player opened
        started_at bigint NOT NULL,                                  -- unix ms: Go!
        full_ms integer NOT NULL,                                    -- the whole clock (setting battle_rules.minutes)
        ends_at bigint NOT NULL,                                     -- unix ms: the result shows (earlier when someone falls)
        skipped boolean NOT NULL DEFAULT false,                      -- finished early with gems
        credited_at bigint,                                          -- unix ms the rewards went to the ledger (NULL: not yet)
        created_at bigint NOT NULL DEFAULT sys.now_ms())""")       # unix ms (0001)
    op.execute("CREATE INDEX ix_battle_player_started ON game.battle (player_id, started_at DESC)")   # a player's latest
    op.execute("CREATE INDEX ix_battle_started ON game.battle (started_at DESC)")                    # admin list


def downgrade() -> None:
    op.execute("DROP TABLE game.battle")                             # indexes go with it
