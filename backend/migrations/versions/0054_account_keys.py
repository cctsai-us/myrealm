"""帳本 (owner 12-04): maids are keyed (player_id, maid_id) from 0055 on; maid_id = 12 letters, not a uuid. A book's
holder_id becomes text (player uuid / maid_id) and a maid's book names whose 分身 it is (of_player). Bank and player
books keep their ids (as text); no data moves (dev had no maid books).

Revision ID: 0054
Revises: 0053
"""
from alembic import op                                               # DDL

revision, down_revision = "0054", "0053"                             # after 0053_accounts
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("ALTER TABLE game.account ALTER COLUMN holder_id TYPE text USING holder_id::text")   # player uuid / maid_id (12 letters)
    op.execute("ALTER TABLE game.account ADD COLUMN of_player uuid")             # a maid's book: whose 分身 (owner 12-04)
    op.execute("UPDATE game.account a SET of_player = m.player_id FROM game.maid m "
               "WHERE a.holder = 'maid' AND m.id::text = a.holder_id")          # any maid book made before 0055: her player
    op.execute("UPDATE game.account a SET of_player = (SELECT o.holder_id::uuid FROM game.entry e "
               "JOIN game.account o ON o.id = e.other_id AND o.holder = 'player' WHERE e.account_id = a.id ORDER BY e.at LIMIT 1) "
               "WHERE a.holder = 'maid' AND a.of_player IS NULL")             # her maid row is gone: the player who first paid her
    op.execute("ALTER TABLE game.account ADD CONSTRAINT ck_account_of_player CHECK ((holder = 'maid') = (of_player IS NOT NULL))")
    op.execute("DROP INDEX game.uq_account")
    op.execute("CREATE UNIQUE INDEX uq_account ON game.account (holder, holder_id, of_player, kind) NULLS NOT DISTINCT")


def downgrade() -> None:
    op.execute("DROP INDEX game.uq_account")
    op.execute("ALTER TABLE game.account DROP CONSTRAINT ck_account_of_player")
    op.execute("ALTER TABLE game.account DROP COLUMN of_player")
    op.execute("ALTER TABLE game.account ALTER COLUMN holder_id TYPE uuid USING holder_id::uuid")   # fails once 12-letter maid ids exist
    op.execute("CREATE UNIQUE INDEX uq_account ON game.account (holder, holder_id, kind) NULLS NOT DISTINCT")
