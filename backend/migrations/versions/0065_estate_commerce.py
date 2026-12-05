"""game.estate_commerce + game.estate_building (owner 12-05): a metro's commercial area (boundary + grid streets) and
every building in it, server-side so buildings can be built / torn down / leased without a new app.
Fields = templates/estates/commerce.json and building.json."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0065"                                               # this migration
down_revision: Union[str, None] = "0064"                             # after player_identity
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("""CREATE TABLE game.estate_commerce (
        id text PRIMARY KEY,                                         -- 12 letters
        metro text NOT NULL,                                         -- Wikidata id, e.g. Q1867
        name jsonb NOT NULL,                                         -- {en, ja, zh_tw, zh_cn}
        boundary jsonb NOT NULL,                                     -- [[lat, lon], ...] polygon
        grid jsonb NOT NULL,                                         -- angle_deg, block_w_m, block_d_m, street_w_m, alley_w_m, alleys
        landmarks jsonb NOT NULL,                                    -- Wikidata ids drawn first
        updated_at bigint NOT NULL DEFAULT sys.now_ms())""")         # unix ms
    op.execute("CREATE INDEX ix_estate_commerce_metro ON game.estate_commerce (metro)")   # a metro's areas
    op.execute("""CREATE TABLE game.estate_building (
        id text PRIMARY KEY,                                         -- 12 letters
        commerce text NOT NULL REFERENCES game.estate_commerce(id) ON DELETE CASCADE,   -- gone with its area
        lat double precision NOT NULL, lon double precision NOT NULL,   -- where
        rot_deg double precision NOT NULL,                           -- front faces, 0 = north
        w_m double precision NOT NULL, d_m double precision NOT NULL,   -- size, metres
        floors int NOT NULL,                                         -- storeys
        style int NOT NULL,                                          -- index into Metros look.styles
        model text,                                                  -- glb asset id; null = cute kit
        sign jsonb,                                                  -- {text{4 langs}, bg, fg}; null = 招租中
        status text NOT NULL,                                        -- vacant / leased / closed
        lessee jsonb,                                                -- {kind: maid|company, id}; null = none
        built_at bigint NOT NULL DEFAULT sys.now_ms(),               -- unix ms
        updated_at bigint NOT NULL DEFAULT sys.now_ms())""")         # unix ms
    op.execute("CREATE INDEX ix_estate_building_commerce ON game.estate_building (commerce)")   # an area's buildings


def downgrade() -> None:
    op.execute("DROP TABLE game.estate_building")                    # buildings first (FK)
    op.execute("DROP TABLE game.estate_commerce")
