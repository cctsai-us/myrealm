"""建議移除 (owner 12-03): game.image_check = one row per picture the reviewer (Claude) has looked at (every status).
result ok / flag; reason = the owner rule it breaks; state open / kept / redrawn (renders page 保留 / 重畫).
asset_id SET NULL when the picture is deleted (重畫), so the row stays as history.

Revision ID: 0047
Revises: 0046
"""
from alembic import op                                               # DDL

revision, down_revision = "0047", "0046"                             # after 測試員
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("""CREATE TABLE game.image_check (
        id uuid PRIMARY KEY,                                         -- uuid7 from the app
        asset_id uuid UNIQUE REFERENCES game.asset (id) ON DELETE SET NULL,   -- each picture looked at once
        result text NOT NULL CHECK (result IN ('ok', 'flag')),       -- ok = passes every rule; flag = suggest removing
        reason text,                                                 -- which rule it breaks (flag only)
        state text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'kept', 'redrawn')),   -- the owner's decision
        decided_at bigint,                                           -- when 保留 / 重畫 was pressed (unix ms)
        created_at bigint NOT NULL DEFAULT sys.now_ms(),             -- when it was looked at
        updated_at bigint NOT NULL DEFAULT sys.now_ms())""")
    op.execute("CREATE INDEX ix_image_check_result_state ON game.image_check (result, state)")   # the tab's list


def downgrade() -> None:
    op.execute("DROP TABLE game.image_check")
