"""Picture variant names <outfit>_<pose> (owner 12-01, era character page): era / battle x front / l45 / r45 /
fight_l / fight_r. Renames the era figure pictures already made (kind figure only)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0036"                                               # this migration
down_revision: Union[str, None] = "0037"                             # after 05's battle table (0037 sits on 0035)
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps

RENAME = [                                                           # (kind, old, new)
    ("figure", "stand_0", "era_front"), ("figure", "stand_-45", "era_l45"), ("figure", "stand_45", "era_r45"),
    ("figure", "maid_stand_0", "era_front"), ("figure", "maid_stand_-45", "era_l45"), ("figure", "maid_stand_45", "era_r45"),
    ("figure", "maid_bs_stand_0", "battle_front"), ("figure", "maid_bs_stand_-45", "battle_l45"),
    ("figure", "maid_bs_stand_45", "battle_r45"),
    ("figure", "maid_bs_won_0", "battle_won_front"), ("figure", "maid_bs_won_-45", "battle_won_l45"),
    ("figure", "maid_bs_won_45", "battle_won_r45"),
    ("figure", "maid_bs_lost_0", "battle_lost_front"), ("figure", "maid_bs_lost_-45", "battle_lost_l45"),
    ("figure", "maid_bs_lost_45", "battle_lost_r45"),
]                                                                    # DB maid pool (fight_b_*) not here: owner 12-01 "non-era maids will have their own rules"


GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # owner 12-01: dev only, names fixed once code settles
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # same transaction: back on even if a rename fails


def upgrade() -> None:
    op.execute(GUARD_OFF)                                            # variant is guarded; this one rename is allowed
    for kind, old, new in RENAME:                                    # one statement per name
        op.execute(f"UPDATE game.asset SET variant = '{new}' WHERE kind = '{kind}' AND variant = '{old}'")
    op.execute(GUARD_ON)


def downgrade() -> None:
    op.execute(GUARD_OFF)
    for kind, old, new in RENAME:                                    # figure maids go back to their maid_ names only by path
        if old.startswith("maid_"):
            continue                                                 # era_* of figures and figure maids cannot be told apart here
        op.execute(f"UPDATE game.asset SET variant = '{old}' WHERE kind = '{kind}' AND variant = '{new}'")
    op.execute(GUARD_ON)
