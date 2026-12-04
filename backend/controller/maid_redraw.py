"""建議移除 (owner 12-03): what the 建議移除 table can do with a maid picture, and doing it.
Maid pictures have no slot: their source is in the .json record next to the file (outfit: src = path; poses:
src_asset_id). redraw = queue the same picture again from the same source, then remove the old one and the pictures
drawn from it (A); those are drawn again when the new one is approved (after_approve)."""
from __future__ import annotations

import json                                                          # the .json record
import uuid                                                          # ids
from pathlib import Path                                             # files

from controller import asset, outfit_render                          # pictures; the jobs that drew them
from helper.errors import AppError                                   # {"code","message"} errors
from model.asset import AssetRepo                                    # reads / purge
from model.era import Era, EraRepo                                   # a maid's era (new_maid)
from model.maid import MaidRepo                                      # is she still there

KINDS = ("outfit", "poses", "new_maid")                              # pictures the product can draw again


def is_maid(a) -> bool:
    return "/assets/maids/" in (a.path or "")                         # maid pictures live under assets/maids/


def _rec(a) -> dict:
    """The picture's .json record ({} when there is none)."""
    p = Path(a.path).with_suffix(".json")
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _maid(db, a):
    """Her maid row, or None when she was deleted."""
    mid = ((a.origin or {}).get("maid") or {}).get("id")             # the maid it was drawn for
    return MaidRepo(db).get(uuid.UUID(mid)) if mid and a.maid_id else None


def _source(db, a, rec: dict):
    """The approved picture this one was drawn from, or None."""
    s = (AssetRepo(db).get(uuid.UUID(rec["src_asset_id"])) if rec.get("src_asset_id")
         else AssetRepo(db).by_path(rec["src"]) if rec.get("src") else None)
    return s if s is not None and s.id != a.id and s.status == "approved" else None


def action(db, a) -> dict:
    """{action: redraw / delete / none, why}: the button the table shows for this maid picture."""
    m = _maid(db, a)
    if m is None:
        return {"action": "delete", "why": "maid_gone"}              # nobody to draw her again
    rec = _rec(a)
    k = rec.get("kind")
    if k not in KINDS:
        return {"action": "delete", "why": "no_redraw"}             # e.g. hires_redo: no job draws it any more
    if k == "new_maid":
        return {"action": "redraw", "why": None} if m.era_id else {"action": "none", "why": "no_era"}   # era maids only
    if _source(db, a, rec) is None:
        return {"action": "delete", "why": "no_source"}             # its source picture is gone
    return {"action": "redraw", "why": None}


def children(db, a) -> list:
    """Her pictures drawn from this one (their .json src / src_asset_id), any status."""
    out = []
    for x in AssetRepo(db).of_maid(a.maid_id):                       # every picture of her
        r = _rec(x)
        if x.id != a.id and (r.get("src_asset_id") == str(a.id) or r.get("src") == a.path):
            out.append(x)
    return out


def plan(db, a) -> dict:
    """What redraw would take with it (the confirm box). Changes nothing."""
    kids = children(db, a) if _rec(a).get("kind") == "outfit" else []   # only outfit pictures have pictures drawn from them
    return {"ids": [x.id for x in kids], "removed": len(kids), "approved": sum(x.status == "approved" for x in kids)}


def redraw(db, a, on_remove=None) -> dict:
    """Queue it again from the same source; only when queued: remove it and its children (A). Returns what to redo.
    on_remove(ids): called with the children's ids just before they go (their own suggestions are closed)."""
    m, rec = _maid(db, a), _rec(a)
    if action(db, a)["action"] != "redraw":
        raise AppError(400, "check.no_redraw", "這張不能重畫")
    k = rec["kind"]
    if k == "outfit":                                                # same source, outfit and photo
        out = outfit_render.enqueue(db, [m.id], "", rec.get("ref"), m.player_id, outfit_code=a.outfit_code,
                                    src_id=_source(db, a, rec).id)
    elif k == "poses":                                               # only this angle of this set
        code, _, yaw = (a.variant or "").rpartition("_")             # stand_-35 -> stand, -35
        out = outfit_render.poses(db, [m.id], code, m.player_id, src_id=_source(db, a, rec).id, yaws=[int(yaw)])
    else:                                                            # new_maid: her era draws her again
        e = EraRepo(db).get(Era, m.era_id)
        out = outfit_render.era_maids(db, e.code, m.player_id, maid_id=m.id)
    if not out["queued"]:                                            # nothing on its way: nothing removed
        return {"queued": [], "removed": 0, "redo": None}
    p = plan(db, a)
    sets = {}                                                        # set code -> angles, for after_approve
    for x in children(db, a):
        if x.variant:
            c, _, y = x.variant.rpartition("_"); sets.setdefault(c, []).append(int(y))
    if on_remove:
        on_remove(p["ids"])                                         # before the rows go (asset_id still set)
    rows = [a] + [x for x in AssetRepo(db).of_maid(a.maid_id) if x.id in p["ids"]]
    files = [(x.path, x.s3_key, list(x.sizes or [])) for x in rows]  # kept before the rows go
    AssetRepo(db).purge_commit(rows)                                 # approved too
    for f in files:
        asset.drop_files(*f)                                         # picture + .json, ai-02 + S3
    redo = {"maid_id": str(m.id), "outfit_code": a.outfit_code, "poses": sets} if sets else None
    return {"queued": out["queued"], "removed": p["removed"], "redo": redo, "ids": p["ids"]}


def after_approve(db, a, redo: dict) -> dict:
    """Her new outfit picture approved -> the removed pose pictures drawn again from it. Returns the redo left."""
    if not is_maid(a) or str(a.maid_id) != redo["maid_id"] or a.outfit_code != redo["outfit_code"] or _rec(a).get("kind") != "outfit":
        return redo                                                  # not the new source
    m = _maid(db, a)
    for code, yaws in redo["poses"].items():                         # each set, only the removed angles
        outfit_render.poses(db, [m.id], code, m.player_id, src_id=a.id, yaws=yaws)
    return {**redo, "poses": {}}                                     # done


def delete(db, a) -> dict:
    """刪除: the DB row, the picture and .json on ai-02, the S3 copies."""
    if action(db, a)["action"] != "delete":
        raise AppError(400, "check.no_delete", "這張要用重畫，不是刪除")
    f = (a.path, a.s3_key, list(a.sizes or []))                      # kept before the row goes
    AssetRepo(db).purge_commit([a])                                  # approved too
    return asset.drop_files(*f)
