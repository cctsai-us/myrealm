"""Owner 12-04 "maid_id is the only key; update the schema first": every era maid gets her game.maid row now, with no
player (player_maid rows still come only when a player hires her). Until now her row was created at her first hire,
so her pictures could not carry maid_id (fk_asset_maid_id_maid). From each era.json (backend/data/eras/<code>/era.json)
of an era in game.era: universe.starter.list -> kind 'persona', universe.maid.list -> kind 'commoner' (+ era_site /
era_event), universe.figure[] with a "maid" block -> kind 'famous' (figure_id = her id); the same values hire() writes
(maid_life.accept / maid_assign). Existing rows are kept as they are. Then her figure pictures get maid_id =
figure_code (as 0056).

Revision ID: 0057
Revises: 0056
"""
import json                                                          # era.json
from pathlib import Path                                             # data folder

import sqlalchemy as sa                                              # bound statements
from alembic import op                                               # DDL / data

revision, down_revision = "0057", "0056"                             # after 0056_figure_maid_id
branch_labels = depends_on = None                                    # no branches

ERAS = Path(__file__).resolve().parents[2] / "data" / "eras"         # backend/data/eras
KEEP = ("id", "name", "nickname", "level", "stats", "weapon", "traits", "persona")   # maid_life.maid_data fields
GUARD_OFF = "ALTER TABLE game.asset DISABLE TRIGGER asset_guard_row"   # asset owner columns are guarded (0009); 0055 pattern
GUARD_ON = "ALTER TABLE game.asset ENABLE TRIGGER asset_guard_row"     # back on at the end


def _rows(u: dict) -> list[dict]:                                    # every maid of one era.json universe
    out = []
    for m in (u.get("starter") or {}).get("list") or []:             # start maids
        out.append({"id": m["id"], "kind": "persona", "figure_id": None, "site": None, "event": None,
                    "data": {k: m[k] for k in KEEP if k in m}})
    for m in (u.get("maid") or {}).get("list") or []:                # era (regular) maids: site + Event
        out.append({"id": m["id"], "kind": "commoner", "figure_id": None, "site": m.get("site_id"), "event": m.get("event_id"),
                    "data": {k: m[k] for k in KEEP if k in m}})
    for f in u.get("figure") or []:                                  # figure maids
        if f.get("maid"):
            src = {"id": f["id"], "name": f.get("name") or {}, "nickname": f.get("nickname") or {}, **f["maid"]}
            out.append({"id": f["id"], "kind": "famous", "figure_id": f["id"], "site": None, "event": None,
                        "data": {k: src[k] for k in KEEP if k in src}})
    return out


def upgrade() -> None:
    bind = op.get_bind()
    eras = dict(bind.execute(sa.text("SELECT code, id FROM game.era")).all())   # code -> era id
    ins = sa.text("INSERT INTO game.maid (id, kind, status, era_id, figure_id, era_site, era_event, data) "
                  "VALUES (:id, :kind, 'approved', :era, :fig, :site, :event, CAST(:data AS jsonb)) "
                  "ON CONFLICT (id) DO NOTHING")                     # rows made by a hire stay as they are
    for code, era_id in eras.items():
        p = ERAS / code / "era.json"
        if not p.is_file():
            continue
        u = json.loads(p.read_text(encoding="utf-8")).get("universe") or {}
        for r in _rows(u):
            bind.execute(ins, {"id": r["id"], "kind": r["kind"], "era": era_id, "fig": r["figure_id"], "site": r["site"],
                               "event": r["event"], "data": json.dumps(r["data"], ensure_ascii=False)})
    op.execute(GUARD_OFF)                                            # allow setting maid_id on existing pictures
    op.execute("UPDATE game.asset a SET maid_id = a.figure_code FROM game.maid m "
               "WHERE a.kind = 'figure' AND a.maid_id IS NULL AND m.id = a.figure_code")   # maids only
    op.execute(GUARD_ON)


def downgrade() -> None:
    pass                                                             # rows and maid_id are right; nothing to undo
