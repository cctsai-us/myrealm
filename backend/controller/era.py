"""Eras -> sites -> events and figures for the admin site (spec 1-3, 2-1, 2-2, 2-4): seed from backend/data/eras
through the API, edit, go live with checks. All DB access through model.era.EraRepo."""
from __future__ import annotations                                   # type hints as text

import json                                                          # era.json files
import uuid                                                          # ids
from pathlib import Path                                             # backend/data/eras

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import asset                                         # image checks
from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Clash, Era, EraRepo, Event, Figure, Site     # Repo + row classes; no sqlalchemy here

ERA_FIELDS = ("no", "region", "region_zh", "name", "years", "summary", "women")   # eras.json fields
SITE_FIELDS = ("no", "name", "date", "region", "summary", "letter", "clue", "boss", "maids",
               "thieves")                                            # site.json fields (pools are in era.json, 0016)
SITE_EDIT = SITE_FIELDS + ("scene_asset_id", "scene_crop")           # what PATCH may change (not code, era, live)
EVENT_FIELDS = ("title", "date", "altered", "prefer", "repair_lines", "mission_fee", "sources", "risks")   # site.json events[]
EVENT_EDIT = EVENT_FIELDS + ("repair_costs", "verified")             # what PATCH may change
PAGE_KEYS = ("no", "kind", "scene", "scene_asset_id", "scene_crop", "figure_ids", "narrative")   # one page in event.pages
FIGURE_FIELDS = ("name", "title", "historical", "design", "reference_images", "full_asset_id", "bust_crop")


def _s(v):
    return str(v) if v else None                                     # uuid -> text for JSON


def _zh(t) -> str:
    return ((t or {}).get("zh") or "").strip()                       # the Chinese text of {zh, en}


def _need(row, what: str):
    if row is None:                                                  # missing id
        raise AppError(404, f"era.no_{what}", "找不到資料")
    return row                                                       # found


def _save(repo: EraRepo, row):
    try:
        return repo.save(row)                                        # insert / update
    except Clash as e:
        raise AppError(409, "era.duplicate", "代號或編號已被使用") from e


def _image(db, asset_id, kind: str, strict: bool = False) -> dict | None:
    """The picture for the admin site; None when none is set. strict (a new choice): 404 when the asset does not
    exist; otherwise a since-deleted pending asset just shows as no picture (pages hold the id, not a foreign key).
    400 when it is the wrong kind."""
    if not asset_id:                                                 # no picture yet
        return None
    try:
        a = asset.get(db, asset_id)                                  # 404 if gone
    except AppError:
        if strict:                                                   # the admin just picked it: say so
            raise
        return None                                                  # stored id of a deleted pending file
    if a.kind != kind:                                               # e.g. a maid face as a scene
        raise AppError(400, "era.bad_image_kind", f"這張圖的種類是 {a.kind}，要用 {kind}")
    return {"id": str(a.id), "status": a.status, "width": a.width, "height": a.height,
            "url": f"/api/v1/admin/assets/{a.id}/file"}              # admin url (pending files too)


def _missing(miss: list[str]) -> None:
    if miss:                                                         # cannot be live
        raise AppError(409, "era.not_ready", "還不能上線，缺少：" + "、".join(miss))


# ---------- eras ----------
ERA_DIR = Path(__file__).resolve().parents[1] / "data" / "eras"      # backend/data/eras/<code>/era.json


def _counts(d: dict) -> dict:
    """What one stored era.json holds, for the list."""
    u = d.get("universe") or {}                                      # race, maid, rift, figure, weapon
    sites = d.get("sites") or []                                     # sites with their events
    return {"sites": len(sites), "events": sum(len(s.get("events") or []) for s in sites),
            "maids": len((u.get("maid") or {}).get("list") or []), "figures": len(u.get("figure") or []),
            "rifts": len((u.get("rift") or {}).get("list") or []), "weapons": len(u.get("weapon") or [])}


def era_view(e: Era) -> dict:
    return {"id": str(e.id), "sid": e.sid, "code": e.code, **{k: getattr(e, k) for k in ERA_FIELDS},   # every field
            "counts": _counts(e.data) if e.data else None, "updated_at": e.updated_at,   # None: not imported yet
            "published": e.published}                                # owner 12-04: era publish toggle


def eras(db) -> list[dict]:
    return [era_view(e) for e in EraRepo(db).eras()]                 # appendix order


def set_published(db, code: str, on: bool) -> dict:
    """Owner 12-04: the /eras page toggle; 404 for an unknown era."""
    e = EraRepo(db).set_published(code, on)                          # write through the Repo
    if e is None:                                                    # no such era
        raise AppError(404, "era.not_found", "沒有這個時代")
    return era_view(e)                                               # the row as the page shows it


def put_era(db, code: str, data: dict) -> dict:
    """Create or update one era from eras.json / era.json."""
    repo = EraRepo(db)                                               # DB access
    e = repo.by_code(Era, code) or Era(id=uuid7(), code=code)        # update or create
    for k in ERA_FIELDS:                                             # only known fields
        if k in data:                                                # only what was sent
            setattr(e, k, data[k])                                   # copy
    return era_view(_save(repo, e))                                  # commit


def delete_era(db, code: str) -> None:
    repo = EraRepo(db)                                               # DB access
    try:
        repo.remove(_need(repo.by_code(Era, code), "era"))           # RESTRICT while it has sites
    except Clash as e:
        raise AppError(409, "era.in_use", "這個時代底下還有地點") from e


def put_data(db, code: str, data: dict) -> dict:
    """Store one whole era.json (templates/era.json) in game.era.data as sent, no check (owner 11-28: 3)."""
    repo = EraRepo(db)                                               # DB access
    e = repo.by_code(Era, code)                                      # the era row, found by its code
    if e is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    e.data = data                                                    # the whole era, as sent
    from controller import maid_life                                 # here: maid_life imports this module
    u = data.get("universe") or {}                                   # owner 12-04: every character into its table
    maids = [{"id": m["id"], "kind": k, "figure_id": None, "era_site": m.get("site_id"), "era_event": m.get("event_id"),
              "data": maid_life.maid_data(m)} for key, k in (("starter", "persona"), ("maid", "commoner"))
             for m in (u.get(key) or {}).get("list") or []]           # start maids, regular maids
    maids += [{"id": f["id"], "kind": "famous", "figure_id": f["id"], "era_site": None, "era_event": None,
               "data": maid_life.maid_data({"id": f["id"], "name": f.get("name") or {}, "nickname": f.get("nickname") or {}, **f["maid"]})}
              for f in u.get("figure") or [] if f.get("maid")]        # figure maids
    gone = repo.sync_characters(e.id, maids, u.get("figure") or [], (u.get("rift") or {}).get("list") or [])
    _save(repo, e)                                                   # commit (era data + characters together)
    return {"code": code, "sites": len(data.get("sites") or []),     # what was stored, for the reply
            "events": sum(len(s.get("events") or []) for s in data.get("sites") or []),
            "gone": gone}                                            # in the DB, no longer in era.json (kept)


def import_one(db, code: str) -> dict:                               # owner 12-02: never every era at once
    """Import action: backend/data/eras/<code>/era.json (templates/era.json format) stored whole in game.era.data."""
    if not code.isidentifier():                                      # folder names only (sanguo_208): no "..", "/", "*"
        raise AppError(400, "era.bad_code", "時代代碼不對")
    f = ERA_DIR / code / "era.json"                                  # this era's file only
    if not f.is_file():                                              # no folder / file for this code
        raise AppError(404, "era.no_file", "這個時代沒有 era.json")
    data = json.loads(f.read_text(encoding="utf-8"))                 # the whole era
    if "universe" not in data:                                       # the old format
        return {"imported": [], "skipped": [{"code": code, "why": "old"}]}
    before = get_data(db, code) or {}                                # what the DB holds now
    if data == before:                                               # owner 12-02: same as the DB -> nothing to import
        return {"imported": [], "skipped": [{"code": code, "why": "same"}], "diff": []}   # no write at all
    diff = _diff(before, data)                                       # owner 12-03: what this import changes, in words
    return {"imported": [put_data(db, code, data)], "skipped": [], "diff": diff}   # same store as PUT /eras/{code}/data


def _diff(old: dict, new: dict) -> list[str]:
    """Owner 12-03: what an import changes, e.g. ["style：改了", "人物：改 1（李肅）"]."""
    out = [f"{k}：{'新增' if k not in old else '刪除' if k not in new else '改了'}"   # top-level fields, e.g. style：改了
           for k in sorted(set(old) | set(new)) if k not in ("sites", "universe") and old.get(k) != new.get(k)]

    def by_id(a, b, label):                                          # one list of items with ids: added / removed / changed (names)
        A, B = {x.get("id"): x for x in a or []}, {x.get("id"): x for x in b or []}
        nm = lambda x: (x.get("name") or x.get("title") or {}).get("zh_tw") or x.get("id")  # its 繁中 name (Events: title), else its id
        add = [nm(B[i]) for i in B if i not in A]                    # new ids
        rem = [nm(A[i]) for i in A if i not in B]                    # gone ids
        chg = [nm(B[i]) for i in B if i in A and A[i] != B[i]]       # same id, other content
        if add or rem or chg:                                        # e.g. 人物：改 2（李肅、王允）
            out.append(f"{label}：" + "，".join(f"{w} {len(L)}（{'、'.join(L[:5])}{'…' if len(L) > 5 else ''}）"
                                                for w, L in (("增", add), ("刪", rem), ("改", chg)) if L))

    by_id(old.get("sites"), new.get("sites"), "地點")
    by_id([ev for s in old.get("sites") or [] for ev in s.get("events") or []],
          [ev for s in new.get("sites") or [] for ev in s.get("events") or []], "Event")
    ou, nu = old.get("universe") or {}, new.get("universe") or {}
    by_id(ou.get("figure"), nu.get("figure"), "人物")
    for k, label in (("maid", "女僕"), ("rift", "Rift"), ("starter", "非時代女僕")):   # lists inside universe
        by_id((ou.get(k) or {}).get("list"), (nu.get(k) or {}).get("list"), label)
    return out


def get_data(db, code: str) -> dict:
    """The whole era.json stored for this era ({} until put)."""
    e = EraRepo(db).by_code(Era, code)                               # the era row
    if e is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    return e.data                                                    # as stored


# ---------- sites ----------
def site_row(s: Site, counts: tuple = (0, 0)) -> dict:
    return {"id": str(s.id), "sid": s.sid, "code": s.code, "era_id": str(s.era_id), **{k: getattr(s, k) for k in SITE_FIELDS},
            "scene_asset_id": _s(s.scene_asset_id), "scene_crop": s.scene_crop, "live": s.live,
            "event_count": counts[0], "event_live": counts[1], "updated_at": s.updated_at}   # list row


def sites(db, era_code: str | None = None) -> list[dict]:
    repo = EraRepo(db)                                               # DB access
    era = _need(repo.by_code(Era, era_code), "era") if era_code else None   # filter
    counts = repo.event_counts()                                     # one query for all
    return [site_row(s, counts.get(s.id, (0, 0))) for s in repo.sites(era.id if era else None)]


def _figure_ids(repo: EraRepo, page: dict, unlinked: list) -> list[str]:
    """Figure ids for a page: given figure_ids, plus seed `characters` entries that are ids of existing figures.
    Anything else (e.g. a placeholder name) is not stored; it is reported in `unlinked`."""
    out = []                                                         # linked figure ids
    for c in list(page.get("figure_ids") or []) + list(page.get("characters") or []):   # admin ids, then seed list
        try:
            fid = uuid.UUID(str(c))                                  # must look like our id
        except ValueError:                                           # e.g. "akechi_mitsuhide"
            fid = None
        if fid and repo.get(Figure, fid) is not None:                # an existing figure
            out.append(str(fid))                                     # link it
        else:                                                        # not a figure of ours
            unlinked.append(str(c))                                  # tell the caller
    return list(dict.fromkeys(out))                                  # no duplicates, order kept


def _risks(repo: EraRepo, risks: list, unlinked: list) -> list:
    """Risks as stored: {text, character_ids}; character_ids keep only ids of existing figures."""
    return [{"text": r.get("text") or {}, "character_ids": _figure_ids(repo, {"characters": r.get("character_ids")}, unlinked)}
            for r in risks or []]                                    # one risk each


def _page(repo: EraRepo, p: dict, no: int, unlinked: list) -> dict:
    """One page as stored in event.pages (JSON: uuids as text)."""
    out = {"no": no, "kind": p["kind"], "scene": p.get("scene") or {},   # number, type, scene {source, url, license, generated}
           "scene_asset_id": _s(p.get("scene_asset_id")), "scene_crop": p.get("scene_crop"),   # picture + crop
           "figure_ids": _figure_ids(repo, p, unlinked), "narrative": p.get("narrative") or {}}   # people + text
    return {k: out[k] for k in PAGE_KEYS}                            # fixed key order


def site(db, site_id: uuid.UUID) -> dict:
    """The site with its scene and every event in full (editor page)."""
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    out = site_row(s, repo.event_counts().get(s.id, (0, 0)))         # base fields
    out["scene"] = _image(db, s.scene_asset_id, "scene")             # picture
    out["era"] = era_view(repo.get(Era, s.era_id))                   # parent
    out["events"] = [event_full(db, e) for e in repo.events(s.id)]   # children
    return out                                                       # whole tree


def put_site(db, code: str, data: dict) -> dict:
    """Create or update a site and its events from site.json (the seed). A live site is never overwritten."""
    repo = EraRepo(db)                                               # DB access
    era = _need(repo.by_code(Era, data["era"]["id"]), "era")         # parent by code
    s = repo.by_code(Site, code)                                     # existing?
    if s is not None and s.live:                                     # never overwrite live content
        raise AppError(409, "era.live", "這個地點已上線，不能用匯入覆蓋")
    s = s or Site(id=uuid7(), code=code, era_id=era.id, no=data["no"], name=data["name"])   # new
    s.era_id = era.id                                                # parent
    for k in SITE_FIELDS:                                            # site.json fields
        if k in data:                                                # only what was sent
            setattr(s, k, data[k])                                   # copy
    _save(repo, s)                                                   # commit
    events = data.get("events", [])                                  # 5 in the plan
    unlinked: list = []                                              # page characters that are not our figures
    for ed in events:                                                # each event by number
        e = repo.event_by_no(s.id, ed["no"]) or Event(id=uuid7(), site_id=s.id, no=ed["no"], title=ed["title"])
        for k in EVENT_FIELDS:                                       # site.json fields; admin fields kept
            if k in ed:                                              # only what was sent
                setattr(e, k, _risks(repo, ed[k], unlinked) if k == "risks" else ed[k])   # copy
        old = {p["no"]: p for p in e.pages or []}                    # keep pictures already chosen
        keep = lambda no: {"scene_asset_id": old.get(no, {}).get("scene_asset_id"),   # noqa: E731 - picture chosen
                           "scene_crop": old.get(no, {}).get("scene_crop"),             # its crop
                           "figure_ids": old.get(no, {}).get("figure_ids") or []}       # people linked in the admin site
        e.pages = [_page(repo, {**p, **keep(p["no"])}, p["no"], unlinked) for p in ed.get("pages", [])]   # json + admin
        _save(repo, e)                                               # commit
    repo.drop_events_after(s.id, max((ed["no"] for ed in events), default=0))   # extra old events go
    return {**site(db, s.id), "unlinked": sorted(set(unlinked))}     # editor view + what was not linked


def _site_ready(db, repo: EraRepo, s: Site) -> None:
    miss = []                                                        # what is missing
    if not _zh(s.name):                                              # 名稱
        miss.append("中文名稱")
    if not (s.date or {}).get("from"):                               # 日期
        miss.append("日期")
    if not _zh(s.letter):                                            # 信
        miss.append("信")
    img = _image(db, s.scene_asset_id, "scene")                      # 場景插圖
    if not img or img["status"] != "approved":                       # must be approved
        miss.append("已核准的場景插圖")
    if not any(e.live for e in repo.events(s.id)):                   # something to play
        miss.append("至少 1 個已上線的 Event")
    _missing(miss)                                                   # raise if any


def patch_site(db, site_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if data.get("scene_asset_id"):                                   # a new picture
        _image(db, data["scene_asset_id"], "scene", strict=True)     # exists, right kind
    for k in SITE_EDIT:                                              # only allowed fields
        if k in data:                                                # only what was sent
            setattr(s, k, data[k])                                   # change it
    if s.live:                                                       # a live site must stay complete
        _site_ready(db, repo, s)                                     # raises; nothing is committed
    _save(repo, s)                                                   # commit
    return site(db, s.id)                                            # editor view


def set_site_live(db, site_id: uuid.UUID, live: bool) -> dict:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if live:                                                         # going live
        _site_ready(db, repo, s)                                     # every check
    s.live = live                                                    # switch
    _save(repo, s)                                                   # commit
    return site(db, s.id)                                            # editor view


def delete_site(db, site_id: uuid.UUID) -> None:
    repo = EraRepo(db)                                               # DB access
    s = _need(repo.get(Site, site_id), "site")                       # 404 if missing
    if s.live:                                                       # players may be sent there
        raise AppError(409, "era.live", "請先停用這個地點")
    repo.remove(s)                                                   # events cascade


# ---------- events ----------
def event_full(db, e: Event) -> dict:
    return {"id": str(e.id), "sid": e.sid, "site_id": str(e.site_id), "no": e.no, **{k: getattr(e, k) for k in EVENT_EDIT},
            "live": e.live,
            "pages": [{**p, "image": _image(db, p.get("scene_asset_id"), "scene")} for p in e.pages]}   # + picture


def _pages_ok(db, pages: list) -> None:
    miss = []                                                        # what is wrong
    kinds = [p["kind"] for p in pages]                               # in order
    if len(kinds) < 3 or kinds[0] != "time_place" or kinds[-1] != "rift" or \
            any(k != "history" for k in kinds[1:-1]):                # time_place, ≥1 history, rift
        miss.append("頁面順序：第 1 頁時間地點、中間至少 1 頁歷史、最後 1 頁斷紋")
    for p in pages:                                                  # every page
        img = _image(db, p.get("scene_asset_id"), "scene")           # its picture
        if not img or img["status"] != "approved":                   # must be approved
            miss.append(f"第 {p['no']} 頁的已核准場景圖")
    _missing(miss)                                                   # raise if any


def _event_ready(db, e: Event) -> None:
    miss = []                                                        # what is missing
    if not e.sources:                                                # 出處
        miss.append("出處")
    if not e.verified:                                               # 史實查證
        miss.append("勾選「已查證」")
    if not e.prefer:                                                 # 偏好屬性 decides the repair time
        miss.append("偏好屬性")
    if e.mission_fee is None:                                        # 任務經費
        miss.append("任務經費")
    if not e.repair_costs:                                           # 修復金幣
        miss.append("每一級的修復金幣")
    texts = [("名稱", e.title), ("竄改後的樣子", e.altered)] + \
        [(f"第 {p['no']} 頁文字", p.get("narrative")) for p in e.pages] + \
        [(f"第 {i} 級台詞", t) for i, t in enumerate(e.repair_lines or [], start=1)]   # every text players see
    waiting = [n for n, t in texts if (t or {}).get("status") != "approved"]   # not approved by CC yet
    if waiting:                                                      # draft / unwritten text
        miss.append("CC 核准的文字（" + "、".join(waiting) + "）")
    _missing(miss)                                                   # these first
    _pages_ok(db, e.pages)                                           # then the pages


def get_event(db, event_id: uuid.UUID) -> dict:
    return event_full(db, _need(EraRepo(db).get(Event, event_id), "event"))   # 404 if missing


def patch_event(db, event_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    unlinked: list = []                                              # risk ids that are not figures
    for k in EVENT_EDIT:                                             # only allowed fields
        if k in data:                                                # only what was sent
            setattr(e, k, _risks(repo, data[k], unlinked) if k == "risks" else data[k])   # change it
    if unlinked:                                                     # admin sent an id that is no figure
        raise AppError(400, "era.no_figure", "風險裡有不存在的人物")
    if e.live:                                                       # live must stay complete
        _event_ready(db, e)                                          # raises; nothing committed
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


def put_pages(db, event_id: uuid.UUID, pages: list[dict]) -> dict:
    """Replace every page; page numbers by list order (1..n)."""
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    unlinked: list = []                                              # ids that are not figures
    for p in pages:                                                  # pictures the admin chose
        if p.get("scene_asset_id"):                                  # picture given
            _image(db, p["scene_asset_id"], "scene", strict=True)    # exists, right kind
    rows = [_page(repo, p, i, unlinked) for i, p in enumerate(pages, start=1)]   # list order = page number
    if unlinked:                                                     # admin sent an id that is no figure
        raise AppError(400, "era.no_figure", "頁面上有不存在的人物")
    if e.live:                                                       # live: check before anything changes
        _pages_ok(db, rows)                                          # raises
    e.pages = rows                                                   # the new pages
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


def set_event_live(db, event_id: uuid.UUID, live: bool) -> dict:
    repo = EraRepo(db)                                               # DB access
    e = _need(repo.get(Event, event_id), "event")                    # 404 if missing
    if live:                                                         # going live
        _event_ready(db, e)                                          # every check
    else:                                                            # going offline
        s = repo.get(Site, e.site_id)                                # its site
        others = [x for x in repo.events(s.id) if x.live and x.id != e.id]   # other live events
        if s.live and not others:                                    # would leave a live site empty
            raise AppError(409, "era.last_live", "這是地點最後一個已上線的史實，請先停用地點")
    e.live = live                                                    # switch
    _save(repo, e)                                                   # commit
    return event_full(db, e)                                         # editor view


# ---------- figures ----------
def figure_row(db, f: Figure, full: bool = False) -> dict:
    out = {"id": str(f.id), "name": f.name, "title": f.title,
           "full_asset_id": _s(f.full_asset_id), "full": _image(db, f.full_asset_id, "figure"),
           "bust_crop": f.bust_crop, "updated_at": f.updated_at}     # list fields
    if full:                                                         # editor: everything
        out.update(historical=f.historical, design=f.design, reference_images=f.reference_images,
                   events=[{"site": s.code, "site_name": s.name, "event_id": str(e.id), "no": e.no, "title": e.title}
                           for s, e in EraRepo(db).events_with_figure(f.id)])   # 出場的史實
    return out                                                       # view


def figures(db) -> list[dict]:
    return [figure_row(db, f) for f in EraRepo(db).figures()]        # oldest first


def create_figure(db, data: dict) -> dict:
    """A new figure; its id is made here (uuid7), never given by the caller."""
    return patch_figure(db, _save(EraRepo(db), Figure(id=uuid7(), name=data["name"])).id, data)   # then the rest


def patch_figure(db, figure_id: uuid.UUID, data: dict) -> dict:
    repo = EraRepo(db)                                               # DB access
    f = _need(repo.get(Figure, figure_id), "figure")                 # 404 if missing
    if data.get("full_asset_id"):                                    # a picture
        _image(db, data["full_asset_id"], "figure", strict=True)     # exists, right kind
    for k in FIGURE_FIELDS:                                          # only known fields
        if k in data:                                                # only what was sent
            setattr(f, k, data[k])                                   # copy
    return figure_row(db, _save(repo, f), True)                      # commit + editor view


def get_figure(db, figure_id: uuid.UUID) -> dict:
    return figure_row(db, _need(EraRepo(db).get(Figure, figure_id), "figure"), True)   # 404 if missing


def delete_figure(db, figure_id: uuid.UUID) -> None:
    repo = EraRepo(db)                                               # DB access
    f = _need(repo.get(Figure, figure_id), "figure")                 # 404 if missing
    if repo.events_with_figure(f.id):                                # still on a page
        raise AppError(409, "era.figure_in_use", "這位人物還在史實頁面上，請先從頁面移除")
    repo.remove(f)                                                   # gone
