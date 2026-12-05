"""Owner 12-04: a team picture can show any characters (maids, figs, rifts), so asset.origin.team names them character_ids,
not maid_ids. Renames the key in the existing team rows (the asset guard is off only for this update).

Revision ID: 0060
Revises: 0059
"""
from alembic import op                                               # DDL / SQL

revision, down_revision = "0060", "0059"                             # after 0059_rename_one_character
branch_labels = depends_on = None                                    # no branches

GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # asset rows are guarded (0009); 0057 pattern
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # back on at the end


def _rename(old: str, new: str) -> None:                             # origin.team {old: [...], layout} -> {new: [...], layout}
    op.execute(GUARD_OFF)
    op.execute(f"UPDATE game.asset SET origin = jsonb_set(origin, '{{team}}', "
               f"((origin->'team') - '{old}') || jsonb_build_object('{new}', origin->'team'->'{old}')) "
               f"WHERE kind = 'team' AND origin->'team' ? '{old}'")
    op.execute(GUARD_ON)


def upgrade() -> None:
    _rename("maid_ids", "character_ids")


def downgrade() -> None:
    _rename("character_ids", "maid_ids")
