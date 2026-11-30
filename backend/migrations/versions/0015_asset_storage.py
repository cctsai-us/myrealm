"""game.asset: where the file is kept. Every file is on ai-02 (path); storage = 's3' once it is also in the bucket
under s3_key (its path relative to ASSET_ROOT), uploaded at s3_at. The guard (0010) does not lock these columns, so an
approved row can still be copied to S3.

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-26
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0014

revision: str = "0015"                                               # this migration
down_revision: Union[str, None] = "0014"                             # after the event field renames
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute("""
        ALTER TABLE game.asset
          ADD COLUMN storage text NOT NULL DEFAULT 'local',          -- local (ai-02 only) or s3 (also in the bucket)
          ADD COLUMN s3_key text,                                    -- key in the bucket = path under ASSET_ROOT
          ADD COLUMN s3_at bigint,                                   -- when it was uploaded
          ADD CONSTRAINT ck_asset_storage CHECK (storage IN ('local', 's3')),
          ADD CONSTRAINT ck_asset_s3 CHECK (storage = 'local' OR (s3_key IS NOT NULL AND s3_at IS NOT NULL))
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_s3, DROP CONSTRAINT ck_asset_storage, "
               "DROP COLUMN s3_at, DROP COLUMN s3_key, DROP COLUMN storage")
