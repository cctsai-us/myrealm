"""建議移除 (owner 12-03): the reviewer (Claude) looks at every picture once (script/image_check.py, admin API) and
records ok / flag + the owner rule it breaks (setting image_check_rules). The renders page lists the flags:
保留 = never suggested again; 重畫 = the slot is drawn again and the old picture deleted (approved: rejected first)."""
from __future__ import annotations

import re                                                            # set number from the slot name
import uuid

from controller import asset, era_figure, maid_redraw, setting       # pictures (get / review), slot redraw, maid pictures, image_check_skip
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms
from model.asset import Refused
from model.image_check import ImageCheck, ImageCheckRepo             # Repo only; no sqlalchemy here


def todo(db, limit: int) -> list[dict]:
    """Pictures not looked at yet: what the reviewer needs to open each one."""
    return [{"asset_id": str(a.id), "path": a.path, "variant": a.variant, "figure_code": a.figure_code,
             "status": a.status, "created_at": a.created_at} for a in ImageCheckRepo(db).unchecked(limit, setting.get(db, "image_check_skip"))]


def record(db, asset_id: uuid.UUID, result: str, reason: str | None) -> dict:
    """One verdict per picture; a flag needs its reason."""
    asset.get(db, asset_id)                                          # 404 when missing
    if result == "flag" and not (reason or "").strip():
        raise AppError(400, "check.no_reason", "建議移除要寫原因")
    try:
        c = ImageCheckRepo(db).add(ImageCheck(asset_id=asset_id, result=result, reason=reason))
    except Refused as e:
        raise AppError(409, "check.done", "這張已經看過") from e
    return {"id": str(c.id), "result": c.result}


def _action(db, a, era) -> dict:
    """The button of one row: redraw / delete / none (+ why) (owner 12-03)."""
    if a is None:
        return {"action": "none", "why": "gone"}                     # already removed
    if era and a.variant:
        return {"action": "redraw", "why": None}                     # era character slot
    if maid_redraw.is_maid(a):
        return maid_redraw.action(db, a)                             # maid pictures
    return {"action": "none", "why": "not_ours"}                     # scenes / others: 保留 only (not built)


def _plan(db, a, era, act: dict) -> dict | None:
    """What 重畫 would take with it (era character slots / maid pictures)."""
    if act["action"] != "redraw":
        return None
    return era_figure.cascade_plan(db, era, a.figure_code, a.variant) if era and a.variant else maid_redraw.plan(db, a)


def flags(db, state: str) -> list[dict]:
    """The 建議移除 table: one row per flagged picture in this state; "ok" = the passed pictures (合格)."""
    out = []
    for c, a in ImageCheckRepo(db).flags(state, setting.get(db, "image_check_skip")):
        era = era_figure.era_of(a.figure_code) if a is not None and a.figure_code else None   # character pictures only
        out.append({"id": str(c.id), "asset_id": str(a.id) if a else None, "variant": a.variant if a else None,
                    "figure_code": a.figure_code if a else None, "status": a.status if a else None,
                    "name": era_figure.name_of(era, a.figure_code) if era else None,   # 4-language name
                    "reason": c.reason, "checked_at": c.created_at, "state": c.state, "decided_at": c.decided_at,
                    **(act := _action(db, a, era) if state == "open" else {"action": "none", "why": None})})   # buttons only while open
        p = _plan(db, a, era, act)                                   # what 重畫 would take with it
        out[-1] |= {"removed": p["removed"] if p else 0, "approved": p["approved"] if p else 0}   # 連帶刪除 column
    return out


def counts(db) -> dict:
    """已看 / 建議移除 / 合格 / 還沒看 (owner 12-03)."""
    return ImageCheckRepo(db).counts(setting.get(db, "image_check_skip"))


def _open(db, check_id: uuid.UUID) -> ImageCheck:
    c = ImageCheckRepo(db).get(check_id)
    if c is None:
        raise AppError(404, "check.not_found", "沒有這筆建議")
    if c.state != "open":
        raise AppError(409, "check.decided", "這筆已經處理過")
    return c


def keep(db, check_id: uuid.UUID) -> dict:
    """保留: this picture is never suggested again."""
    c = ImageCheckRepo(db).decide(_open(db, check_id), "kept", now_ms())
    return {"id": str(c.id), "state": c.state}


def reopen(db, check_id: uuid.UUID) -> dict:
    """Owner 12-03: a kept row is suggested again (state open, decided_at cleared)."""
    r = ImageCheckRepo(db); c = r.get(check_id)                       # the row
    if c is None or c.state != "kept":                               # only 已保留 rows
        raise AppError(409, "check.not_kept", "只有已保留的可以改回待處理")
    r.decide(c, "open", None)                                        # back to the 待處理 list
    return {"id": str(c.id), "state": c.state}


def preview(db, check_id: uuid.UUID) -> dict:
    """For the confirm box: how many pictures go with this one (and how many of them are approved)."""
    c = _open(db, check_id)
    a = asset.get(db, c.asset_id) if c.asset_id else None
    era = era_figure.era_of(a.figure_code) if a is not None and a.figure_code else None
    p = _plan(db, a, era, _action(db, a, era))                       # era character / maid picture
    return {"removed": p["removed"] if p else 0, "approved": p["approved"] if p else 0}


def redraw(db, check_id: uuid.UUID) -> dict:
    """重畫: draw the slot again, delete the old picture, and (owner 12-03, A) remove every picture drawn from it;
    those slots are drawn again when the new picture is approved. Nothing changes when nothing could be queued."""
    c = _open(db, check_id)
    a = asset.get(db, c.asset_id) if c.asset_id else None
    era = era_figure.era_of(a.figure_code) if a is not None and a.figure_code else None
    if a is not None and maid_redraw.is_maid(a) and not era:        # owner 12-03: maid pictures
        out = maid_redraw.redraw(db, a, lambda ids: ImageCheckRepo(db).close_assets(ids, now_ms()))   # queued, then old + children removed; their suggestions closed first
        if not out["queued"]:
            return {**out, "state": c.state}                         # nothing changed
        if out["redo"]:
            ImageCheckRepo(db).set_redo(c, out["redo"])              # pose pictures wait for the new outfit picture
        ImageCheckRepo(db).decide(c, "redrawn", now_ms())
        return {"queued": out["queued"], "removed": out["removed"], "state": c.state}
    if era is None or not a.variant:
        raise AppError(400, "check.no_redraw", "這張不是時代角色的圖，不能重畫")
    was, code, slot = a.status, a.figure_code, a.variant             # kept: the row goes in era_figure.redraw
    if was == "approved":
        asset.review(db, a.id, "rejected", f"建議移除：{c.reason}")   # approved pictures cannot be redrawn
    out = era_figure.redraw(db, era, a.id)                           # {queued, skipped, deleted}
    if not out["deleted"]:
        if was == "approved":
            asset.review(db, a.id, "approved", a.review_note)        # nothing queued: as it was
        return {**out, "state": c.state, "removed": 0}
    plan = era_figure.cascade_plan(db, era, code, slot)
    ImageCheckRepo(db).close_assets(plan["ids"], now_ms())           # their own suggestions: done
    gone = era_figure.cascade(db, era, code, slot)                   # the pictures drawn from the old one
    m = re.match(r"s(\d+)_", slot)
    if gone["slots"]:                                                # wait for the new source, then draw them
        ImageCheckRepo(db).set_redo(c, {"era": era, "figure_code": code, "set": int(m[1]) if m else None,
                                        "source": slot, "slots": gone["slots"]})
    ImageCheckRepo(db).decide(c, "redrawn", now_ms())
    return {**out, "state": c.state, "removed": gone["removed"]}


def after_approve(db, a) -> list[str]:
    """Owner 12-03 (A): a new picture approved -> draw the removed slots that are drawn straight from it.
    Masked era fronts: era_figure.mask_followups queued them already, so only the record is updated."""
    if maid_redraw.is_maid(a) and a.maid_id:                         # owner 12-03: her removed pose pictures
        for c in ImageCheckRepo(db).open_maid_redo(str(a.maid_id)):
            ImageCheckRepo(db).set_redo(c, maid_redraw.after_approve(db, a, c.redo))
    if not a.figure_code or not a.variant:
        return []
    queued = []
    for c in ImageCheckRepo(db).open_redo(a.figure_code):
        r = c.redo
        direct = era_figure.descendants(db, r["era"], a.figure_code, a.variant, direct=True)
        mine = [s for s in r["slots"] if s in direct]                # the removed slots this picture is the source of
        if not mine:
            continue
        if not era_figure.MASK_FRONT.match(a.variant):               # no double jobs with mask_followups
            queued += era_figure.render_slots(db, r["era"], a.figure_code, mine, r["set"])["queued"]
        ImageCheckRepo(db).set_redo(c, {**r, "slots": [s for s in r["slots"] if s not in mine]})   # the rest waits
    return queued


def delete(db, check_id: uuid.UUID) -> dict:
    """刪除 (owner 12-03): a maid picture that cannot be drawn again -> its row, files and S3 copies."""
    c = _open(db, check_id)
    a = asset.get(db, c.asset_id) if c.asset_id else None
    if a is None or not maid_redraw.is_maid(a):
        raise AppError(400, "check.no_delete", "只有女僕圖可以在這裡刪除")
    if maid_redraw.action(db, a)["action"] != "delete":              # checked before anything changes
        raise AppError(400, "check.no_delete", "這張要用重畫，不是刪除")
    ImageCheckRepo(db).decide(c, "deleted", now_ms())                # this suggestion: done (before the row goes)
    return {"id": str(c.id), "state": c.state, **maid_redraw.delete(db, a)}
