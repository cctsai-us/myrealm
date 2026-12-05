"""Review of era content (owner 11-29): every Event page has a status (pending / approved / rejected) and a review
{note, by, at}; every media item too. Event scene pictures are 9:16, 1440x2560. A rejected page needs a reason.
"Regen the event" queues one job per Event on render:scene (08's scene worker) and puts its pages back to pending.
The repo file backend/data/eras/<code>/era.json is the source; every change is written there, then stored in the DB."""
import json                                                          # era.json, queue jobs
import random                                                        # new figure ids
import string                                                        # A-Za-z for ids
import uuid                                                          # asset ids in era.json are strings
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, era, setting, workflow                 # register pictures; store era.data; shared rules (owner 12-05); active scene workflows
from core.redis import get_redis                                     # the scene queue
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # review time

SCENE_QUEUE = "render:scene"                                         # Redis list the scene worker pops (myrealm_08)
SCENE_SIZE = (1440, 2560)                                            # 9:16, the largest screen (owner 11-29)
STATUSES = ("pending", "approved", "rejected")
EVENT_STATUSES = ("draft", "published", "unpublished")               # owner 11-30: an Event is shown to players only when published


def _load(code: str) -> tuple[Path, dict]:                           # the repo era.json
    f = era.ERA_DIR / code / "era.json"
    if not f.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代的 era.json")
    return f, json.loads(f.read_text(encoding="utf-8"))


def _ready(ev: dict) -> bool:                                         # owner 11-30: a letter and every scene approved
    return bool((ev.get("letter") or {}).get("zh_tw")) and bool(ev.get("pages")) and all(
        p.get("status") == "approved" and (p.get("scene") or {}).get("asset_id") for p in ev["pages"])


def _event_status(ev: dict) -> None:                                  # auto publish when ready; a manual unpublish sticks
    if not _ready(ev):
        ev["status"] = "draft"                                       # something missing: never shown to players
    elif ev.get("status") != "unpublished":
        ev["status"] = "published"                                   # ready: published unless the owner took it down


def _store(db, code: str, f: Path, d: dict) -> None:                 # file first, then the DB copy
    for s in d["sites"]:
        for e in s["events"]:
            for p in e["pages"]:
                if not (p.get("scene") or {}).get("asset_id"):
                    p["status"] = "draft"                            # owner 11-30: no picture = draft, not pending
            _event_status(e)                                         # every change (review, letter, new picture, regen) re-checks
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
    _review(page, status, note, who)                                 # the page (checks status + reason)
    aid = (page.get("scene") or {}).get("asset_id")                  # its processed picture, if any
    if aid and status != "pending" and asset.get(db, uuid.UUID(aid)).status != status:   # only a real change
        asset.review(db, uuid.UUID(aid), status, note)               # same review on the asset (players read approved only)
    _store(db, code, f, d)
    return {"page_id": page_id, "status": page["status"], "review": page["review"]}


def publish_event(db, code: str, event_id: str, published: bool, who: str) -> dict:
    """Owner 11-30: publish / unpublish one Event by hand; publish only when its letter and every scene are approved."""
    f, d = _load(code)
    ev = next((e for s in d["sites"] for e in s["events"] if e.get("id") == event_id), None)
    if ev is None:
        raise AppError(404, "event.not_found", "這個時代沒有這個 Event")
    if published and not _ready(ev):
        raise AppError(400, "event.not_ready", "信或圖還沒齊：要有信，而且每一頁的圖都核准")
    ev["status"] = "published" if published else "unpublished"      # _store keeps it (ready + not unpublished)
    _store(db, code, f, d)
    return {"event_id": event_id, "status": ev["status"]}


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
            "event": ("title", "date", "altered", "prefer", "letter", "repair_lines", "mission_fee", "sources", "risks", "scene_prompt"),
            "page": ("kind", "figure_ids", "narrative", "scene"),
            "figure": ("name", "role", "persona", "traits", "media", "maid"),   # owner 12-01: + name / role / persona (characters page)
            "rift": ("site_id", "event_id", "level", "name", "nickname", "traits", "persona", "stats", "weapon"),   # owner 12-01: + the characters page fields
            "maid": ("name", "nickname", "traits", "persona", "stats", "weapon")}   # owner 12-01: a regular maid (universe.maid.list)


def add_figure(db, code: str, fig: dict, who: str) -> dict:
    """Owner 12-01: one new figure in universe.figure (template fields; the server makes its id); repo era.json first, then the DB."""
    f, d = _load(code)                                               # the repo era.json
    figs = d.setdefault("universe", {}).setdefault("figure", [])     # its figure list
    name = (fig.get("name") or {}).get("zh_tw")                      # 4-language name required
    if not name:
        raise AppError(400, "figure.no_name", "人物要有 zh_tw 名字")
    if any(x["name"].get("zh_tw") == name for x in figs):            # never twice
        raise AppError(409, "figure.exists", "人物表已經有這個人")
    used = {x.get("id") for x in figs}                               # ids already taken
    while (fid := "".join(random.choice(string.ascii_letters) for _ in range(12))) in used:
        pass                                                         # new 12-letter id
    figs.append({**{k: v for k, v in fig.items() if k != "id"}, "id": fid,
                 "media": {"normal": {"images": [], "videos": []}, "battle_suit": {"images": [], "videos": []}}})   # template media, empty
    _store(db, code, f, d)                                           # repo era.json first, then the DB
    return figs[-1]                                                  # what is stored


def put_pool(db, code: str, kind: str, gender: str, part: str, items: list[dict], who: str = "") -> dict:
    """Replace universe.<kind>.traits_pool.<gender>.<part> (suits: {suit, id, inner}); repo era.json first, then the DB."""
    if any(not (x.get("id") and x.get("inner")) for x in items):     # every suit needs an id and its words
        raise AppError(400, "pool.bad_item", "每一套都要有 id 和 inner")
    f, d = _load(code)                                               # the repo era.json
    pool = d.setdefault("universe", {}).setdefault(kind, {}).setdefault("traits_pool", {}).setdefault(gender, {})
    pool[part] = [{"suit": True, "id": x["id"], "inner": x["inner"]} for x in items]   # same shape as the maid pool
    _store(db, code, f, d)                                           # file first, then the DB
    return {"kind": kind, "gender": gender, part: pool[part]}


def edit_node(db, code: str, node_id: str, fields: dict, who: str) -> dict:
    """Change some fields of one site / Event / page (found by its 12-letter id); only the keys of EDITABLE for that
    node; the repo era.json first, then the DB. A page whose narrative or scene changes goes back to pending."""
    f, d = _load(code)
    for fg in (d.get("universe") or {}).get("figure") or []:         # era figures (12-letter ids) first
        if fg.get("id") != node_id:                                  # not this one
            continue
        bad = [k for k in fields if k not in EDITABLE["figure"] or not isinstance(fields[k], dict)]   # only traits / media / maid, each an object
        if bad or not fields:                                        # nothing else, and something to write
            raise AppError(400, "era.not_editable", f"figure 只能改 name、role、persona、traits、media、maid：{', '.join(bad) or '（空）'}")
        if "traits" in fields:
            fg["traits"] = {**(fg.get("traits") or {}), **fields["traits"]}   # only the given parts (look / normal / battle_suit); the rest kept
        if "media" in fields:
            fg["media"] = fields["media"]                            # media replaced whole ({normal, battle_suit})
        if "maid" in fields:
            m = fg.setdefault("maid", {})                            # this fig-maid's maid block
            m.update({k: v for k, v in fields["maid"].items() if k != "traits"})   # level / stats / weapon / media as given
            m["traits"] = {**(m.get("traits") or {}), **(fields["maid"].get("traits") or {})}   # only normal / battle_suit given; the rest kept
        for k in ("name", "role", "persona"):                        # owner 12-01: 4-language name / role, persona
            if k in fields:
                fg[k] = fields[k]                                    # replaced whole (the page sends the full object)
        _store(db, code, f, d)                                       # repo era.json first, then the DB
        return {"kind": "figure", "id": node_id, **{k: fg[k] for k in fields}}   # what is stored now
    for rf in ((d.get("universe") or {}).get("rift") or {}).get("list") or []:   # era rifts (12-letter ids)
        if rf.get("id") != node_id:                                  # not this one
            continue
        bad = [k for k in fields if k not in EDITABLE["rift"]]       # only these three
        if bad or not fields:                                        # nothing else, and something to write
            raise AppError(400, "era.not_editable", f"rift 不能改：{', '.join(bad) or '（空）'}")
        rf.update(fields)                                            # write them
        _store(db, code, f, d)                                       # repo era.json first, then the DB
        return {"kind": "rift", "id": node_id, **{k: rf[k] for k in fields}}   # what is stored now
    u = d.get("universe") or {}
    for mt in ((u.get("maid") or {}).get("list") or []) + ((u.get("starter") or {}).get("list") or []):   # regular + non-event maids (owner 12-01)
        if mt.get("id") != node_id:                                  # not this one
            continue
        bad = [k for k in fields if k not in EDITABLE["maid"]]       # only the characters page fields
        if bad or not fields:                                        # nothing else, and something to write
            raise AppError(400, "era.not_editable", f"maid 不能改：{', '.join(bad) or '（空）'}")
        mt.update(fields)                                            # write them (each replaced whole)
        _store(db, code, f, d)                                       # repo era.json first, then the DB
        return {"kind": "maid", "id": node_id, **{k: mt[k] for k in fields}}   # what is stored now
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


def rule_keys() -> list[str]:
    """Owner 12-05: the by-era rules = the keys of templates/era/rules.json (never a list in code)."""
    from controller import schema                                    # the templates folder
    return [k for k in json.loads((schema.ROOT / "era" / "rules.json").read_text(encoding="utf-8")) if not k.startswith("_")]


def rules_view(db, code: str) -> dict:
    """費用 page (owner 12-05): this era's rules, each {value, shared}: shared = not set in its era.json, the shared setting shown."""
    mine = (era.get_data(db, code) or {}).get("rules") or {}         # the DB copy of the era's era.json
    return {k: {"value": mine[k], "shared": False} if mine.get(k) is not None else {"value": setting.get(db, k, None), "shared": True}
            for k in rule_keys()}


def put_rule(db, code: str, key: str, value, who: str) -> dict:
    """One rule of one era -> its era.json rules[key] (checked as the setting PUT checks it), file first, then the DB copy."""
    if key not in rule_keys():
        raise AppError(404, "era.no_rule", f"沒有這個規則：{key}")
    setting._check(db, key, value)                                   # the setting PUT's own check: a bad formula / odds = 400, never stored
    f, d = _load(code)
    d.setdefault("rules", {})[key] = value
    _store(db, code, f, d)
    return {"code": code, "key": key, "value": value}


def register_base(db, code: str, page_id: str, path: str, who: str) -> dict:
    """The owner's real-photo base picture of one page -> media pool (kind media, folder scene_base/<era>, approved: the
    owner chose it) -> this page's scene.base_asset_id. The file must be under ASSET_ROOT (PNG / JPEG)."""
    p = Path(path)
    if not p.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    _, w, h = asset._image_size(p.read_bytes())                      # whole file: a camera JPEG's EXIF can push the size past 64 KB (owner 12-01)
    f, d = _load(code)
    page = _page(d, page_id)
    a, _ = asset._pool_add(db, p, "media", {"folder": f"scene_base/{code}", "source": "scene_base", "page_id": page_id},
                           page["scene"].get("source") or None, "photo", w, h)
    page["scene"]["base_asset_id"] = str(a.id)
    _store(db, code, f, d)
    return {"page_id": page_id, "base_asset_id": str(a.id), "width": w, "height": h}
