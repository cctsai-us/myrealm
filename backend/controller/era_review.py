"""Review of era content (owner 11-29): every Event page has a status (pending / approved / rejected) and a review
{note, by, at}; every media item too. Event scene pictures are 9:16, 1440x2560. A rejected page needs a reason.
"Regen the event" queues one job per Event on render:scene (08's scene worker) and puts its pages back to pending.
The repo file backend/data/eras/<code>/era.json is the source; every change is written there, then stored in the DB."""
import json                                                          # era.json, queue jobs
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, era, workflow                          # register pictures; store era.data; active scene workflows
from core.redis import get_redis                                     # the scene queue
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # review time

SCENE_QUEUE = "render:scene"                                         # Redis list the scene worker pops (myrealm_08)
SCENE_SIZE = (1440, 2560)                                            # 9:16, the largest screen (owner 11-29)
STATUSES = ("pending", "approved", "rejected")


def _load(code: str) -> tuple[Path, dict]:                           # the repo era.json
    f = era.ERA_DIR / code / "era.json"
    if not f.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代的 era.json")
    return f, json.loads(f.read_text(encoding="utf-8"))


def _store(db, code: str, f: Path, d: dict) -> None:                 # file first, then the DB copy
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    era.put_data(db, code, d)


def _page(d: dict, page_id: str) -> dict:                            # one Event page by its id
    for s in d["sites"]:
        for e in s["events"]:
            for p in e["pages"]:
                if p.get("id") == page_id:
                    return p
    raise AppError(404, "page.not_found", "這個時代沒有這一頁")


def _review(target: dict, status: str, note: str, who: str) -> None:  # one status + review on a page or media item
    if status not in STATUSES:
        raise AppError(400, "review.bad_status", "狀態只能是 pending、approved、rejected")
    if status == "rejected" and not (note or "").strip():
        raise AppError(400, "review.no_reason", "退回要填原因")
    target["status"] = status
    target["review"] = {"note": (note or "").strip(), "by": who, "at": now_ms()}


def register_scene(db, code: str, page_id: str, path: str, who: str) -> dict:
    """A processed scene picture on ai-02 (under ASSET_ROOT) -> asset (kind scene, copied to S3) -> this page's scene;
    the page goes back to pending. Only 9:16 at 1440x2560."""
    p = Path(path)
    if not p.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    _, w, h = asset._image_size(p.read_bytes()[:65536])              # size from the header
    if (w, h) != SCENE_SIZE:
        raise AppError(400, "scene.bad_size", f"場景圖要 1440×2560（9:16），這張是 {w}×{h}")
    f, d = _load(code)
    page = _page(d, page_id)
    a = asset.register(db, {"kind": "scene", "path": str(p), "model": "scene", "width": w, "height": h,
                            "filename": p.name})                     # S3 first, then the row
    page["scene"]["asset_id"] = str(a.id)                            # the processed picture of this page
    _review(page, "pending", "", who)                                # new picture: review again
    _store(db, code, f, d)
    return {"page_id": page_id, "asset_id": str(a.id), "status": "pending"}


def review_page(db, code: str, page_id: str, status: str, note: str, who: str) -> dict:
    """Approve or reject one page (a reason is required to reject)."""
    f, d = _load(code)
    page = _page(d, page_id)
    _review(page, status, note, who)
    _store(db, code, f, d)
    return {"page_id": page_id, "status": page["status"], "review": page["review"]}


def review_media(db, code: str, asset_id: str, status: str, note: str, who: str) -> dict:
    """Approve or reject one media item ({order, asset_id, url, status, review}) anywhere in the era."""
    f, d = _load(code)
    hits = []                                                        # every media item with this asset

    def walk(x):
        if isinstance(x, dict):
            if x.get("asset_id") == asset_id and "order" in x:       # a media item, not a scene
                hits.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    if not hits:
        raise AppError(404, "media.not_found", "這個時代沒有這個素材")
    for x in hits:
        _review(x, status, note, who)
    _store(db, code, f, d)
    return {"asset_id": asset_id, "status": status, "items": len(hits)}


def regen_event(db, code: str, event_id: str, who: str, page_ids: list[str] | None = None) -> dict:
    """Regen one Event: one job on render:scene for the scene worker; its pages go back to pending.
    page_ids (owner 11-29, optional): only those pages of the Event; the other pages keep their picture and status."""
    f, d = _load(code)
    ev = next((e for s in d["sites"] for e in s["events"] if e.get("id") == event_id), None)
    if ev is None:
        raise AppError(404, "event.not_found", "這個時代沒有這個 Event")
    own = [p["id"] for p in ev["pages"]]                             # this Event's pages, in order
    if page_ids and not set(page_ids) <= set(own):                   # a page of another Event / unknown
        raise AppError(400, "page.not_in_event", "這些頁不屬於這個 Event")
    pick = [i for i in own if not page_ids or i in page_ids]         # all pages when none given
    job = {"id": str(uuid7()), "kind": "scene_event", "era": code, "event_id": event_id,
           "page_ids": pick, "size": list(SCENE_SIZE), "by": who,
           "workflows": {st: workflow.active(db, st) for st in ("scene_edit", "scene_25d", "scene_upscale")}}   # graphs + config: the worker needs no DB
    get_redis().rpush(SCENE_QUEUE, json.dumps(job, ensure_ascii=False))   # the scene worker takes it
    for p in ev["pages"]:
        if p["id"] in pick:
            _review(p, "pending", "", who)                           # regenerated: review again (only the picked pages)
    _store(db, code, f, d)
    return {"queued": job["id"], "pages": job["page_ids"]}


EDITABLE = {"site": ("name", "date", "summary", "letter"),                    # what the era pages may change, per node
            "event": ("title", "date", "altered", "prefer", "repair_lines", "mission_fee", "sources", "risks", "scene_prompt"),
            "page": ("kind", "figure_ids", "narrative", "scene")}


def edit_node(db, code: str, node_id: str, fields: dict, who: str) -> dict:
    """Change some fields of one site / Event / page (found by its 12-letter id); only the keys of EDITABLE for that
    node; the repo era.json first, then the DB. A page whose narrative or scene changes goes back to pending."""
    f, d = _load(code)
    for s in d["sites"]:
        hits = [("site", s)] + [("event", e) for e in s["events"]] + [("page", p) for e in s["events"] for p in e["pages"]]
        for kind, node in hits:
            if node.get("id") != node_id:
                continue
            bad = [k for k in fields if k not in EDITABLE[kind]]
            if bad:
                raise AppError(400, "era.not_editable", f"{kind} 不能改：{', '.join(bad)}")
            node.update(fields)
            if kind == "page" and ({"narrative", "scene"} & set(fields)):
                _review(node, "pending", "", who)                    # changed: review again
            _store(db, code, f, d)
            return {"kind": kind, "id": node_id, **{k: node[k] for k in fields}}
    raise AppError(404, "node.not_found", "這個時代沒有這個 id")


def pick_screen(db, code: str, slot: str, asset_id: str, who: str) -> dict:
    """One per-era screen slot ("<screen>.<slot>", scope era in the screen file) -> this era's era.json screens ("" clears)."""
    f, d = _load(code)
    s = d.setdefault("screens", {})
    if asset_id:
        s[slot] = asset_id
    else:
        s.pop(slot, None)
    _store(db, code, f, d)
    return {"code": code, "screens": s}


def register_base(db, code: str, page_id: str, path: str, who: str) -> dict:
    """The owner's real-photo base picture of one page -> media pool (kind media, folder scene_base/<era>, approved: the
    owner chose it) -> this page's scene.base_asset_id. The file must be under ASSET_ROOT (PNG / JPEG)."""
    p = Path(path)
    if not p.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    _, w, h = asset._image_size(p.read_bytes()[:65536])
    f, d = _load(code)
    page = _page(d, page_id)
    a, _ = asset._pool_add(db, p, "media", {"folder": f"scene_base/{code}", "source": "scene_base", "page_id": page_id},
                           page["scene"].get("source") or None, "photo", w, h)
    page["scene"]["base_asset_id"] = str(a.id)
    _store(db, code, f, d)
    return {"page_id": page_id, "base_asset_id": str(a.id), "width": w, "height": h}
