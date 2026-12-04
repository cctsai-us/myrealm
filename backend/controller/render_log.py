"""最近產圖 (owner 12-01): every generated picture, newest first, with where it belongs — scene pictures: era › site ›
Event › page; era character pictures: era › character (figure / maid / rift / non-event maid) and the Events it is in;
anything else: its kind — plus the jobs not finished yet (character queue of every era, scene queue). Read only."""
import json                                                          # queue items

from controller import asset, era, outfit_render                     # pictures, era.json of every era, character queue
from controller.era_review import SCENE_QUEUE                        # the scene queue (08's worker)
from core.redis import get_redis                                     # its items
from helper.time import now_ms                                       # when this answer was made
from model.maid import MaidRepo                                      # who is on a maid picture (owner 12-02)

GROUPS = ("character", "scene", "other")                             # the page's type filter


def _index(db) -> tuple[list, dict, dict, dict]:
    """(eras [{code, name}], scene asset id -> place, character id -> who, event id -> place) over every era.json."""
    eras, scenes, chars, events = [], {}, {}, {}
    for e in era.eras(db):
        d = era.get_data(db, e["code"]) or {}
        if not d.get("sites"):                                       # not imported in the new layout
            continue
        en = d.get("name") or {}
        eras.append({"code": e["code"], "name": en})
        for s in d["sites"]:
            for ev in s.get("events") or []:
                events[ev["id"]] = {"era": e["code"], "era_name": en, "site": s.get("name") or {}, "event": ev.get("title") or {}, "event_id": ev["id"], "site_id": s["id"]}
                for i, p in enumerate(ev.get("pages") or []):
                    aid = (p.get("scene") or {}).get("asset_id")
                    if aid:                                          # the page's current scene picture
                        scenes[aid] = {**events[ev["id"]], "page": i + 1, "page_kind": p.get("kind")}
                    for fid in p.get("figure_ids") or []:            # where each figure appears
                        chars.setdefault(fid, {"in": set()})["in"].add(ev["id"])
        u = d.get("universe") or {}
        groups = [("figure", u.get("figure") or [])] + [(k, (u.get(k) or {}).get("list") or []) for k in ("maid", "rift", "starter")]
        for k, people in groups:
            for x in people:
                kind = "fig_maid" if k == "figure" and x.get("maid") else k
                c = chars.setdefault(x["id"], {"in": set()})
                c.update({"era": e["code"], "era_name": en, "name": x.get("name") or {}, "kind": kind})
                if x.get("event_id"):                                # regular maids / rifts belong to one Event
                    c["in"].add(x["event_id"])
    return eras, scenes, chars, events


def recent(db, limit: int = 200, era_code: str | None = None, group: str | None = None, status: str | None = None,
           kind: str | None = None) -> dict:
    """{at, eras, jobs, pictures}; filters: era code, group (character / scene / other), status, character kind (owner 12-03)."""
    eras, scenes, chars, events = _index(db)
    where_ev = lambda ids: [{"event_id": i, "event": events[i]["event"], "site": events[i]["site"], "site_id": events[i]["site_id"]}
                            for i in sorted(ids) if i in events]     # Events a character is in
    pics = []
    rows = asset.search(db, status=status, limit=500)                # newest first (capped by the repo)
    maids = {m.id: m for m in MaidRepo(db).by_ids(list({a.maid_id for a in rows if a.maid_id}))}   # one query (owner 12-02)
    for a in rows:
        if a.kind == "scene" and str(a.id) in scenes:
            g, at = "scene", scenes[str(a.id)]
        elif a.figure_code and a.figure_code in chars:
            c = chars[a.figure_code]; g = "character"
            at = {"era": c.get("era"), "era_name": c.get("era_name"), "name": c.get("name"), "kind": c.get("kind"), "events": where_ev(c["in"])}
        elif a.kind == "scene":                                      # an older scene picture no page uses now
            g, at = "scene", {}
        else:
            g, at = "other", {}
        if (group and g != group) or (era_code and at.get("era") != era_code) or (kind and at.get("kind") != kind):   # kind = one character kind
            continue
        pics.append({"id": str(a.id), "group": g, "kind": a.kind, "variant": a.variant, "status": a.status, "figure_id": a.figure_code,
                     "url": f"/api/v1/admin/assets/{a.id}/file", "width": a.width, "height": a.height,
                     "created_at": a.created_at, "at": at,
                     "path": a.s3_key or a.path, "model": a.model, "style": a.style, "outfit": a.outfit_code,   # owner 12-02: more info
                     "sizes": list(a.sizes or []), "note": a.review_note,
                     "maid": ({"id": str(a.maid_id), "name": (maids[a.maid_id].data or {}).get("name") or {},
                               "kind": maids[a.maid_id].kind, "status": maids[a.maid_id].status} if a.maid_id in maids else None)})
        if len(pics) >= limit:
            break
    jobs = []
    if group in (None, "character"):
        for e in eras:
            if era_code and e["code"] != era_code:
                continue
            for j in outfit_render.figure_jobs(e["code"])["jobs"]:   # 07's character jobs of this era
                c = chars.get(j.get("figure_id") or "", {})
                if kind and c.get("kind") != kind:                   # only jobs of this kind
                    continue
                jobs.append({**j, "group": "character", "era": e["code"], "era_name": e["name"], "name": c.get("name"), "kind": c.get("kind")})
    if group in (None, "scene") and not kind:                      # scene jobs have no character kind
        for i, x in enumerate(get_redis().lrange(SCENE_QUEUE, 0, -1)):   # waiting scene jobs, next one first
            j = json.loads(x); ev = events.get(j.get("event_id") or "", {})
            if era_code and j.get("era") != era_code:
                continue
            qa = int((j.get("id") or "0").replace("-", "")[:12] or "0", 16) or None   # uuid7: first 48 bits = unix ms queued (owner 12-01 time column)
            jobs.append({"job": j.get("id"), "state": "queued", "ahead": i, "group": "scene", "era": j.get("era"), "queued_at": qa,
                         "era_name": ev.get("era_name"), "site": ev.get("site"), "event": ev.get("event"), "pages": len(j.get("page_ids") or [])})
    return {"at": now_ms(), "eras": eras, "jobs": jobs, "pictures": pics}
