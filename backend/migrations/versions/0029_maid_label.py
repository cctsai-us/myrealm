"""game.label + game.maid_label (owner 11-29: "add a label feature to the list page so i can label maids"; the
自訂素材 pick list filters by one or more labels). A label's name is 4 languages; a maid can carry many labels."""
from typing import Union

from alembic import op

revision: str = "0029"
down_revision: Union[str, None] = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE game.label (
        id uuid PRIMARY KEY,
        name jsonb NOT NULL,                                          -- {zh_tw, en, ja, zh_cn}
        created_at bigint NOT NULL DEFAULT sys.now_ms(),
        updated_at bigint NOT NULL DEFAULT sys.now_ms())""")
    op.execute("""CREATE TABLE game.maid_label (
        maid_id uuid NOT NULL REFERENCES game.maid(id) ON DELETE CASCADE,
        label_id uuid NOT NULL REFERENCES game.label(id) ON DELETE CASCADE,
        PRIMARY KEY (maid_id, label_id))""")
    op.execute("CREATE INDEX ix_maid_label_label_id ON game.maid_label (label_id)")


def downgrade() -> None:
    op.execute("DROP TABLE game.maid_label")
    op.execute("DROP TABLE game.label")
