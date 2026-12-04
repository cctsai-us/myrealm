"""Maid key (owner 12-04): maid_id is the only unique id of a maid; a player's own version of her is keyed
(player_id, maid_id). game.maid = one row per maid (id = 12 letters: her era.json id, or a new one); game.player_maid (new;
the old one was archived 11-28, archive.player_maid, untouched) = one row per player per maid (data = that player's
version, wage, training, leaving, site/Event).
Every table that pointed at a per-player copy (uuid) now points at (player_id, maid_id); pictures point at maid_id and
keep their player_id (in-game look stays in that player's game, owner 12-04). Not reversible: copies are merged.
Before running: no maid-kind render job queued or running (myrealm_art 12-04); worker not restarted mid-switch.

Revision ID: 0055
Revises: 0054
"""
from alembic import op                                               # DDL

revision, down_revision = "0055", "0054"                             # after myrealm_rule's 0054_account_keys
branch_labels = depends_on = None                                    # no branches

GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # asset owner columns are guarded (0009); 0036 pattern
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # same transaction: back on at the end


def upgrade() -> None:
    # 1. a new 12-letter id for maids that have no era.json id (pool / candidate maids); volatile = one per row
    op.execute("""CREATE FUNCTION pg_temp.rand12() RETURNS text LANGUAGE sql VOLATILE AS $$
        SELECT string_agg(substr('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
                                 1 + floor(random() * 52)::int, 1), '')            -- one random letter A-Za-z
          FROM generate_series(1, 12) $$""")                                       # 12 of them

    # 2. map: every old maid row (uuid) -> her maid_id and the player whose copy it was
    op.execute("""CREATE TEMP TABLE m_map ON COMMIT DROP AS
        SELECT m.id AS old_id,                                                     -- the copy's uuid
               COALESCE(m.source_id, m.data->>'id', pg_temp.rand12()) AS new_id,   -- era.json id, else her data.id (global/maids.json), else a new one
               m.player_id,                                                        -- whose copy (NULL = pool maid)
               m.created_at                                                        -- for picking one row below
          FROM game.maid m""")
    op.execute("CREATE UNIQUE INDEX ON m_map (old_id)")                            # fast lookups

    # 3. drop every foreign key into game.maid (its id type changes below); re-added in step 11
    op.execute("""DO $$ DECLARE r record; BEGIN
        FOR r IN SELECT conrelid::regclass AS t, conname FROM pg_constraint
                  WHERE contype = 'f' AND confrelid = 'game.maid'::regclass
        LOOP EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', r.t, r.conname); END LOOP; END $$""")

    # 4. game.player_maid: one row per player per maid (the 11-28 archive.player_maid is not touched)
    op.execute("""CREATE TABLE game.player_maid (
          player_id      uuid NOT NULL,                                            -- the player
          maid_id        text NOT NULL,                                            -- the maid (game.maid.id)
          data           jsonb NOT NULL DEFAULT '{}'::jsonb,                       -- this player's version of her (level, stats ...)
          site_id        uuid,                                                     -- reg-maid: her site in this player's game
          event_id       uuid,                                                     -- reg-maid: her Event in this player's game
          hired_at       bigint,                                                   -- joined this player
          paid_day       integer,                                                  -- yyyymmdd (Taiwan) of the last wage day settled
          unpaid_days    smallint NOT NULL DEFAULT 0,                              -- days in a row unpaid
          training_to    smallint,                                                 -- level in class for; NULL = free
          training_until bigint,                                                   -- the class ends
          left_at        bigint,                                                   -- she left; NULL = still here
          left_reason    text,                                                     -- unpaid / recruited
          created_at     bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at     bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_player_maid PRIMARY KEY (player_id, maid_id),              -- owner 12-04: the composite key
          CONSTRAINT ck_player_maid_unpaid CHECK (unpaid_days >= 0),               -- as on game.maid (0039)
          CONSTRAINT ck_player_maid_left_reason CHECK (left_reason IS NULL OR left_reason IN ('unpaid', 'recruited')))""")

    # 5. fill it: one row per (player, maid); a re-hired maid keeps her current copy, else the newest
    op.execute("""INSERT INTO game.player_maid (player_id, maid_id, data, site_id, event_id, hired_at, paid_day,
                                               unpaid_days, training_to, training_until, left_at, left_reason, created_at)
        SELECT DISTINCT ON (m.player_id, k.new_id)                                -- one per player per maid
               m.player_id, k.new_id, m.data, m.site_id, m.event_id, m.hired_at, m.paid_day,
               m.unpaid_days, m.training_to, m.training_until, m.left_at, m.left_reason, m.created_at
          FROM game.maid m JOIN m_map k ON k.old_id = m.id
         WHERE m.player_id IS NOT NULL                                             -- copies only (pool maids have none)
         ORDER BY m.player_id, k.new_id, (m.left_at IS NULL) DESC, m.hired_at DESC NULLS LAST, m.created_at DESC""")

    # 5b. one maid_hired log per old copy with hired_at (owner 12-04 via myrealm_rule): a re-hire shares one
    #     player_maid row from now on, so the player level counts hires from player_log, not from hired_at
    op.execute("""INSERT INTO game.player_log (id, player_id, kind, at, detail)
        SELECT gen_random_uuid(), m.player_id, 'maid_hired', m.hired_at,          -- the hire time of that copy
               jsonb_build_object('maid_id', k.new_id)                            -- her 12-letter maid_id
          FROM game.maid m JOIN m_map k ON k.old_id = m.id
         WHERE m.player_id IS NOT NULL AND m.hired_at IS NOT NULL             -- copies that were hired
    """)
    #     and one maid_left log per old copy with left_at (owner 12-04 via myrealm_rule): reason = left_reason
    op.execute("""INSERT INTO game.player_log (id, player_id, kind, at, detail)
        SELECT gen_random_uuid(), m.player_id, 'maid_left', m.left_at,            -- when that copy left
               jsonb_build_object('maid_id', k.new_id, 'reason', m.left_reason)   -- e.g. unpaid
          FROM game.maid m JOIN m_map k ON k.old_id = m.id
         WHERE m.player_id IS NOT NULL AND m.left_at IS NOT NULL              -- copies that left
    """)

    # 6. game.maid: one row per maid, id = maid_id (text); the per-player columns are gone (now in player_maid)
    op.execute("ALTER TABLE game.maid ALTER COLUMN id TYPE text USING id::text")   # uuid -> text (pk index rebuilt)
    op.execute("""DELETE FROM game.maid m                                          -- keep one row per maid:
         WHERE m.id NOT IN (SELECT DISTINCT ON (new_id) old_id::text FROM m_map    -- a pool row first, else the oldest copy
                             ORDER BY new_id, (player_id IS NULL) DESC, created_at)""")
    op.execute("UPDATE game.maid m SET id = k.new_id FROM m_map k WHERE m.id = k.old_id::text")   # her maid_id
    op.execute("""ALTER TABLE game.maid
          DROP CONSTRAINT IF EXISTS ck_maid_era_place,                             -- was about player/site/Event (0040)
          DROP COLUMN player_id, DROP COLUMN site_id, DROP COLUMN event_id,        -- per player now (their indexes go too)
          DROP COLUMN hired_at, DROP COLUMN paid_day, DROP COLUMN unpaid_days,
          DROP COLUMN training_to, DROP COLUMN training_until, DROP COLUMN left_at, DROP COLUMN left_reason,
          DROP COLUMN source_id""")                                                # = id now

    # 7. battle points at a player's maid: (player_id, maid_id)
    op.execute("ALTER TABLE game.battle ALTER COLUMN maid_id TYPE text USING maid_id::text")   # uuid copy -> text
    op.execute("UPDATE game.battle x SET maid_id = k.new_id FROM m_map k WHERE x.maid_id = k.old_id::text")   # her maid_id
    # maid_outfit / player_era_weapon point at the archived player_maid (0 rows on dev 12-04): not touched

    # 8. tables that point at the maid herself: maid_id (text)
    for t in ("maid_candidate", "maid_offer", "render_job", "asset"):             # one maid_id column each
        op.execute(f"ALTER TABLE game.{t} ALTER COLUMN maid_id TYPE text USING maid_id::text")   # indexes rebuilt
    op.execute(GUARD_OFF)                                                          # asset.maid_id / player_id are guarded
    op.execute("""UPDATE game.asset a SET player_id = COALESCE(a.player_id, k.player_id)   -- a copy's picture stays in that player's game
          FROM m_map k WHERE a.maid_id = k.old_id::text""")
    for t in ("maid_candidate", "maid_offer", "asset"):
        op.execute(f"UPDATE game.{t} x SET maid_id = k.new_id FROM m_map k WHERE x.maid_id = k.old_id::text")
    op.execute(GUARD_ON)
    op.execute("ALTER TABLE game.render_job ADD COLUMN player_id uuid")            # art 12-04: outfit / team / redraw jobs are per player
    op.execute("""UPDATE game.render_job j SET player_id = k.player_id, maid_id = k.new_id
          FROM m_map k WHERE j.maid_id = k.old_id::text""")

    # 9. labels are on the maid herself: merge the copies' labels (no duplicates)
    op.execute("ALTER TABLE game.maid_label ALTER COLUMN maid_id TYPE text USING maid_id::text")
    op.execute("""CREATE TEMP TABLE l_new ON COMMIT DROP AS
        SELECT DISTINCT k.new_id AS maid_id, l.label_id FROM game.maid_label l JOIN m_map k ON l.maid_id = k.old_id::text""")
    op.execute("DELETE FROM game.maid_label l USING m_map k WHERE l.maid_id = k.old_id::text")   # the old rows
    op.execute("INSERT INTO game.maid_label (maid_id, label_id) SELECT maid_id, label_id FROM l_new")   # one per maid per label

    # 10. image checks remember a maid to redraw in JSON (redo.maid_id)
    op.execute("""UPDATE game.image_check c SET redo = jsonb_set(c.redo, '{maid_id}', to_jsonb(k.new_id))
          FROM m_map k WHERE c.redo ->> 'maid_id' = k.old_id::text""")

    # 10b. maid books (myrealm_rule 0054: ("maid", maid_id, player_id)); none in dev on 12-04, any made since move too
    op.execute("""UPDATE game.account a SET holder_id = k.new_id                     -- copy uuid -> her maid_id
          FROM m_map k WHERE a.holder = 'maid' AND a.holder_id = k.old_id::text""")   # of_player already = that player

    # 10c. player level log (myrealm_rule 12-04): maid_level_up rows name the maid in detail.maid_id
    op.execute("""UPDATE game.player_log g SET detail = jsonb_set(g.detail, '{maid_id}', to_jsonb(k.new_id))
          FROM m_map k WHERE g.kind = 'maid_level_up' AND g.detail ->> 'maid_id' = k.old_id::text""")

    # 10d. a fight against another player's maid keeps her in battle.foe (JSON): her maid_id + her owner (battle.py 12-04)
    op.execute("""UPDATE game.battle b SET foe = b.foe || jsonb_build_object('id', k.new_id, 'player_id', k.player_id::text)
          FROM m_map k WHERE b.foe ->> 'kind' = 'maid' AND b.foe ->> 'id' = k.old_id::text""")

    # 11. foreign keys back
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_player_id_player "
               "FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE")
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_maid_id_maid "
               "FOREIGN KEY (maid_id) REFERENCES game.maid (id)")                  # a maid with players is never deleted
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_site_id_site "
               "FOREIGN KEY (site_id) REFERENCES game.site (id) ON DELETE RESTRICT")   # as on game.maid (0018)
    op.execute("ALTER TABLE game.player_maid ADD CONSTRAINT fk_player_maid_event_id_event "
               "FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE RESTRICT")
    for t, on_del in (("battle", "CASCADE"),):                                     # a player's maid -> her fights
        op.execute(f"ALTER TABLE game.{t} ADD CONSTRAINT fk_{t}_player_id_maid_id_player_maid FOREIGN KEY (player_id, maid_id) "
                   f"REFERENCES game.player_maid (player_id, maid_id) ON DELETE {on_del}")
    for t, on_del in (("maid_candidate", "NO ACTION"), ("maid_offer", "SET NULL"), ("render_job", "CASCADE"),
                      ("asset", "SET NULL"), ("maid_label", "CASCADE")):          # the maid herself (as before)
        op.execute(f"ALTER TABLE game.{t} ADD CONSTRAINT fk_{t}_maid_id_maid FOREIGN KEY (maid_id) "
                   f"REFERENCES game.maid (id) ON DELETE {on_del}")
    op.execute("ALTER TABLE game.render_job ADD CONSTRAINT fk_render_job_player_id_player "
               "FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE")



def downgrade() -> None:
    raise NotImplementedError("0055 merges per-player copies into one maid; restore the dev dump taken before it")
