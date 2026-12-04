"""Owner 12-04 "get all data into DB": every figure and rift of an era gets its own row, keyed by its era.json id
(12 letters A-Za-z), like game.maid (0055 / 0057). game.fig / game.rift hold the whole era.json entry (data). Pictures
point at their owner: game.asset.fig_id / rift_id (maid pictures keep maid_id); a 'figure' picture has exactly one
owner. Existing pictures are filled from figure_code (fig-maid pictures stay under maid_id).

Revision ID: 0058
Revises: 0057
"""
import json                                                          # era.json
from pathlib import Path                                             # data folder

import sqlalchemy as sa                                              # bound statements
from alembic import op                                               # DDL / data

revision, down_revision = "0058", "0057"                             # after 0057_era_maid_rows
branch_labels = depends_on = None                                    # no branches

ERAS = Path(__file__).resolve().parents[2] / "data" / "eras"         # backend/data/eras
GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # asset owner columns are guarded (0009); 0055 pattern
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # back on at the end
TABLE = """CREATE TABLE game.{t} (
  id text PRIMARY KEY CHECK (id ~ '^[A-Za-z]{{12}}$'),
  era_id uuid NOT NULL REFERENCES game.era(id) ON DELETE RESTRICT,
  data jsonb NOT NULL DEFAULT '{{}}',
  created_at bigint NOT NULL DEFAULT sys.now_ms(),
  updated_at bigint NOT NULL DEFAULT sys.now_ms())"""                # id = era.json id; data = its whole entry


def upgrade() -> None:
    op.execute(TABLE.format(t="fig"))                                # 人物
    op.execute(TABLE.format(t="rift"))                               # rift
    bind, ins = op.get_bind(), "INSERT INTO game.{t} (id, era_id, data) VALUES (:id, :era, CAST(:d AS jsonb))"
    for code, era_id in bind.execute(sa.text("SELECT code, id FROM game.era")).all():   # every era in the DB
        p = ERAS / code / "era.json"                                 # its file
        if not p.is_file():
            continue                                                 # no file: nothing to copy
        u = json.loads(p.read_text(encoding="utf-8")).get("universe") or {}
        for f in u.get("figure") or []:                              # every figure (fig-maids too)
            bind.execute(sa.text(ins.format(t="fig")), {"id": f["id"], "era": era_id, "d": json.dumps(f, ensure_ascii=False)})
        for r in (u.get("rift") or {}).get("list") or []:            # every rift
            bind.execute(sa.text(ins.format(t="rift")), {"id": r["id"], "era": era_id, "d": json.dumps(r, ensure_ascii=False)})
    op.execute("ALTER TABLE game.maid ADD CONSTRAINT ck_maid_id CHECK (id ~ '^[A-Za-z]{12}$')")   # maid_id form
    op.execute("ALTER TABLE game.asset ADD COLUMN fig_id text REFERENCES game.fig(id) ON DELETE SET NULL, "
               "ADD COLUMN rift_id text REFERENCES game.rift(id) ON DELETE SET NULL")   # picture owners
    op.execute(GUARD_OFF)                                            # allow filling owners on existing rows
    op.execute("UPDATE game.asset a SET fig_id = a.figure_code FROM game.fig f "
               "WHERE a.kind = 'figure' AND a.maid_id IS NULL AND f.id = a.figure_code")   # fig-maid pics stay maid_id
    op.execute("UPDATE game.asset a SET rift_id = a.figure_code FROM game.rift r "
               "WHERE a.kind = 'figure' AND r.id = a.figure_code")   # rift pictures
    op.execute(GUARD_ON)                                             # guard back on
    op.execute("ALTER TABLE game.asset ADD CONSTRAINT ck_asset_figure_one_owner CHECK "   # renamed in 0059
               "(kind <> 'figure' OR num_nonnulls(maid_id, fig_id, rift_id) = 1)")   # exactly one owner
    op.execute("CREATE INDEX ix_asset_fig_id ON game.asset (fig_id)")    # a fig's pictures
    op.execute("CREATE INDEX ix_asset_rift_id ON game.asset (rift_id)")  # a rift's pictures


def downgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_figure_one_owner, DROP COLUMN fig_id, DROP COLUMN rift_id")
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_id")
    op.execute("DROP TABLE game.rift")
    op.execute("DROP TABLE game.fig")
