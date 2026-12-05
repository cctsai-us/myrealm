"""Admin renders, queued in Redis and run one by one by worker/render.py through gpu_mgmt; each result is registered
as a pending asset.
- every character picture (era figures, figure maids, era maids, rifts, maids not in any era) is a "figure" job from
  era_figure.render / render_slots (owner 12-04: the old outfit / pose-set / new_maid paths are removed).
- team pictures (approved pictures put together), 2.5D landmarks."""
from __future__ import annotations                                   # type hints as text

import json                                                          # queue entries
import random                                                        # an era maid's persona: any of the 4
import string                                                        # A-Za-z for new ids
import uuid                                                          # ids
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, metro, player, setting, workflow     # pictures, 2.5D landmarks, a valid player, prompt templates, workflows

from model.maid import Maid, MaidRepo                                 # her row; reads through MaidRepo
from model.asset import AssetRepo                                     # angle pictures (team, owner 12-04)
from model.era import Era, EraRepo                                    # characters of an era (team filter)
from core.redis import get_redis                                     # the queue
from helper.errors import AppError                                   # {"code","message"} errors

QUEUE = "render:outfit"                                              # Redis list the worker pops from (both kinds)
FAILED = "render:outfit:failed"                                      # jobs that failed (worker writes, page counts)
CURRENT = "render:outfit:running"                                    # hash job id -> {id, kind}: jobs being drawn now (owner 11-29: several loops)
UPLOADS = "uploads"                                                  # subfolder of ASSET_ROOT for uniform photos
ERAS = Path(__file__).resolve().parents[1] / "data" / "eras"         # era.json templates (era_figure reads it from here)
MAX_MAIDS = 50                                                       # one outfit request at most
MAX_SETS = 25                                                        # one new-maid request at most (= 100 maids)


def _three_d(db) -> dict:                                            # owner 11-29: every maid picture goes through the 3D base body
    return {"pose_3d": workflow.active(db, "pose_3d"), "pass_25d_head": workflow.active(db, "pass_25d_head")}   # AnyPose + head-kept 2.5D


META = "render:figure:meta"                                          # hash job id -> its summary (owner 12-01: recent page shows drawing jobs too)


def _push(job: dict, front: bool = False) -> str:                    # one job onto the queue; front: to the head (team, owner 12-04)
    if job.get("kind") == "figure":                                  # era characters: keep a summary while it is drawn
        get_redis().hset(META, job["id"], json.dumps({k: job.get(k) for k in ("id", "era", "figure_id", "variant_outfit", "set")}
                                                     | {"queued_at": int(__import__("time").time() * 1000)}, ensure_ascii=False))
    r = get_redis()
    (r.lpush if front else r.rpush)(QUEUE, json.dumps(job, ensure_ascii=False))   # the worker takes it
    return job["id"]                                                 # for the reply


def save_upload(data: bytes, filename: str) -> str:                  # an uploaded uniform photo -> its server path
    ext = Path(filename).suffix.lower()                              # .png / .jpg / .webp
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):                # images only
        raise AppError(400, "upload.bad_type", "只接受 png、jpg、webp")
    if not 0 < len(data) <= 15 * 1024 * 1024:                        # not empty, at most 15 MB
        raise AppError(400, "upload.bad_size", "檔案要在 15 MB 以內")
    d = asset.root() / UPLOADS                                       # ASSET_ROOT/uploads
    d.mkdir(parents=True, exist_ok=True)                             # first upload: create it
    p = d / f"{uuid7()}{ext}"                                        # never the caller's file name
    p.write_bytes(data)                                              # saved
    asset.to_s3(p)                                                   # owner rule: every asset local + S3 (11-29)
    return str(p)                                                    # the id the page sends back

GLOBAL = Path(__file__).resolve().parents[1] / "data" / "global"     # traits.json, maids.json, personas/maid.json
E4 = {"en": "", "ja": "", "zh_tw": "", "zh_cn": ""}                  # no name source yet: empty in 4 languages


def _g(name: str) -> dict:                                           # one global data file
    return json.loads((GLOBAL / name).read_text(encoding="utf-8"))

def _look_text(look: dict) -> str:                                   # look codes -> English words of global/traits.json (c213b33, head-shot maids)
    opts = _g("traits.json")["female"]["look"]                       # key -> options
    return ", ".join(o["en"] for k, v in look.items() for o in opts.get(k, []) if o["id"] == v and o.get("en"))


def _new_id() -> str:                                               # 12 letters A-Za-z, mixed case (owner 11-28)
    while not ((s := "".join(random.choice(string.ascii_letters) for _ in range(12))).lower() != s != s.upper()):
        pass
    return s


def _pick_name(g: dict) -> dict:
    """A name for a maid not in any era: from global/names.json (templates/era/names.json, same as the eras' pools;
    owner 11-29: zh_tw now, other languages later), never one another maid of global/maids.json already has."""
    used = {(c.get("name") or {}).get("zh_tw") for c in g["list"]}
    free = [n for n in _g("names.json")["female"] if n["zh_tw"] not in used]
    if not free:
        raise AppError(409, "names.empty", "global/names.json 的名字用完了")
    return {**E4, **random.choice(free)}


def name_global_maids(db) -> dict:
    """Give every maid of global/maids.json without a name one from the pool; the JSON and her game.maid row."""
    g = _g("maids.json")
    done = []
    for c in g["list"]:
        if (c.get("name") or {}).get("zh_tw"):
            continue
        c["name"] = _pick_name(g)
        m = MaidRepo(db).get(c["id"])                                # 0055: maid.id = her 12-letter id
        if m is not None:
            m.data = {**(m.data or {}), "name": c["name"]}           # a new dict: JSONB is saved
            MaidRepo(db).commit()
        done.append({"id": c["id"], "name": c["name"]["zh_tw"], "db": m is not None})
    (GLOBAL / "maids.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"named": done}


def global_maids(db, count: int, outfit_text: str = "", date=None,
                 headshot: dict | None = None) -> dict:              # owner 12-02: a head-shot maid's photo goes with her first job
    """count maids not in any era: same fields as an era regular maid, every value picked from global/traits.json,
    the normal pool of global/maids.json ({season: {city: [suit]}}, owner 12-01), global/personas/maid.json and the
    settings; stored whole in game.maid.data; then her first picture: look + persona expression + her normal outfit of
    the season of `date` (setting season_months; no date: any of her seasons); outfit_text overwrites the outfit.
    Owner 12-04: a new maid belongs to no player (player_maid rows come when a player hires her)."""
    g = _g("maids.json")                                             # the source, as era.json for era maids
    looks, pool = g["traits_pool"]["female"]["look"], g["traits_pool"]["female"]["normal"]   # options of this file
    personas = _g("personas/maid.json")["personas"]                  # every maid has a persona
    lvl, (lo, hi), sta = (setting.get(db, k) for k in ("new_maid_level", "new_stat_range", "stamina_initial"))
    months = setting.get(db, "season_months")                        # {"spring": [3, 4, 5], ...} from settings, never in code
    season = next((s for s, ms in months.items() if date.month in ms), None) if date else None   # date given -> its season
    battle = [o.code for o in MaidRepo(db).outfits("battle_suit")]   # owner 12-04: non-era battle suits = the Outfits tab's active battle suits
    jobs, made = [], []
    for _ in range(count):
        suits = {s: random.choice([x for c in cities.values() for x in c])   # owner 12-01: one outfit per season, from any city
                 for s, cities in pool.items() if any(cities.values())}
        suit = suits.get(season) or random.choice(list(suits.values()))     # her first picture: that season's outfit, else any season
        c = {"id": _new_id(), "name": _pick_name(g), "nickname": dict(E4), "persona": random.choice(personas),
             "level": lvl["reg_maid"], "stats": {**{k: random.randint(lo, hi) for k in ("strength", "intelligence", "endurance")}, "stamina": sta},
             "traits": {"look": {k: random.choices(v, weights=[o.get("weight", 1) for o in v])[0]["id"]   # by weight (default 1)
                                 for k, v in looks.items()},
                        "normal": {s: {"suit": True, "id": x["id"]} for s, x in suits.items()},   # {season: {suit, id}}
                        **({"battle_suit": {"outfit": random.choice(battle)}} if battle else {})},   # an Outfits-tab code (none active: no battle slots)
             "media": {"normal": {"images": [], "videos": []}, "uniform": {"images": [], "videos": []}}}
        m = Maid(id=c["id"], kind="persona", status="pending", data=c)   # 0055: id = her 12-letter id; no era, no site / Event
        MaidRepo(db).add(m)                                          # her row only: no player yet (owner 12-04)
        MaidRepo(db).commit()                                        # through the Repo (MVC)
        g["list"].append(c)                                          # the JSON keeps every maid, as era.json
        (GLOBAL / "maids.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # written first: render reads her from it
        if headshot:                                                 # owner 12-04 "revert that datouzhao code": head-shot maids use the c213b33 new_maid job again
            prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings (as c213b33)
            look = ", ".join(x for x in (_look_text(c["traits"]["look"]), c["persona"]["expression"]["en"]) if x)   # her look + expression words
            jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                               "hires": workflow.active(db, "maid_base").get("config"), **_three_d(db),   # hi-res of the first picture (owner 11-29)
                               "prompt": prompt.format(look=look, uniform=outfit_text.strip() or suit["inner"]),
                               "headshot": headshot}))                # owner 12-02: the worker then puts her head on it
            made.append(m.id)
            continue
        from controller import era_figure                            # owner 12-04: one render for every character (late import: era_figure imports this module)
        jobs += era_figure.render(db, era_figure.GLOBAL_ERA, [c["id"]], [0], None, prefix="s1_",   # slot s1_era_front, as an era maid's
                                  outfit_text=outfit_text.strip() or suit["inner"],   # the season's suit, or the given words
                                  job_extra={"headshot": headshot} if headshot else None)["queued"]   # head-shot maids: then her head
        made.append(m.id)
    return {"maids": made, "queued": jobs}


GROUPS = {"maid": ("new_maid",), "custom": ("poses", "team", "figure"), "landmark": ("landmark",)}   # which admin tab each job kind belongs to (+ 地標, world map tab)


def _running(r) -> list[dict]:                                       # every job being drawn now (one per worker loop)
    return [{k: x for k, x in json.loads(v).items() if k != "job"} for v in r.hvals(CURRENT)]   # owner 12-03: the stored whole job stays in Redis (restart), never sent to pages


def status() -> dict:                                                # what the admin page shows ("產圖中")
    r = get_redis()                                                  # the queue lives here
    queued = r.llen(QUEUE)                                           # waiting for the worker
    run = _running(r)                                                # jobs being drawn now (several loops)
    running = len(run)
    kinds = [json.loads(x).get("kind", "outfit") for x in r.lrange(QUEUE, 0, -1)]   # every waiting job's kind
    rk = [j.get("kind", "outfit") for j in run]                      # kinds being drawn
    groups = {g: {"queued": sum(k in ks for k in kinds), "running": sum(k in ks for k in rk)} for g, ks in GROUPS.items()}   # per tab (owner 11-29)
    return {"queued": queued, "running": running, "total": queued + running, "failed": r.llen(FAILED), **groups}   # counts only


def status_of(ids: list[str]) -> dict:                              # progress of these jobs only (owner 11-29)
    r = get_redis()
    want = set(ids)                                                  # the job ids one click queued
    raw = [json.loads(x) for x in r.lrange(QUEUE, 0, -1)]            # every waiting job, in order
    queued = [j.get("id") for j in raw]
    jobs = [j.get("kind", "outfit") for j in raw]                    # their kinds
    run = _running(r)                                                # jobs being drawn now
    run_ids = {j.get("id") for j in run}
    failed = {json.loads(x).get("id") for x in r.lrange(FAILED, 0, -1)}   # jobs that failed
    left = sum(i in want for i in queued) + len(want & run_ids)      # ours still waiting or drawing
    first = next((k for k, i in enumerate(queued) if i in want), None)
    before = [] if (want & run_ids) or first is None else jobs[:first] + [j.get("kind", "outfit") for j in run if j.get("id") not in want]   # others' jobs before our first
    ahead = {g: sum(k in ks for k in before) for g, ks in GROUPS.items()}   # 前面還有 女僕 x、自訂 y
    return {"total": len(want), "left": left, "ahead": ahead, "running": bool(want & run_ids), "failed": len(want & failed),
            "running_n": len(want & run_ids), "queued_n": sum(i in want for i in queued)}   # owner 11-30: 繪製中 / 排隊中 counts


TEAM = GLOBAL / "poses" / "team_layouts.json"                        # team layouts + turn words (owner 11-29)


def team_layouts() -> dict:                                          # for the admin page: codes and names only
    d = json.loads(TEAM.read_text(encoding="utf-8"))                 # the file
    return {"layouts": [{"code": l["code"], "name": l["name"], "slots": len(l["slots"])} for l in d["team_layouts"]],
            "turns": [{"code": t["code"], "name": t["name"]} for t in d["team_turns"]]}   # no prompts on the page

def _her_words(src) -> str:                                          # the words her picture was drawn with (its .json record)
    rec = Path(src.path).with_suffix(".json")
    r = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else {}
    return r.get("pass_prompt") or r.get("prompt") or src.prompt or ""


def outfit_maids(db, outfit_code: str, player_id: uuid.UUID | None = None) -> list[dict]:
    """Who wears this outfit in approved pose pictures (owner 11-29: team shots picked by outfit): maid + her variants."""
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    by: dict[str, set] = {}
    for a in asset.approved_poses_in(db, outfit_code):              # approved pose pictures in this outfit
        by.setdefault(str(a.maid_id), set()).add(a.variant)
    out = []
    for mid, vs in by.items():
        if MaidRepo(db).mine(pid, mid) is not None:                 # this player's maids only (0055: player_maid)
            out.append({"maid_id": mid, "variants": sorted(vs)})
    return out


ANG = {"front": 0, "l45": -45, "r45": 45}                            # era angle words -> yaw (era_figure.ANGLE)


def _sets(pics) -> dict[str, dict[int, object]]:                     # set name -> {yaw: newest approved picture}
    out: dict = {}
    for a in pics:                                                   # newest first: the first one per (set, yaw) wins
        g, _, w = a.variant.rpartition("_")                          # s1_era_front -> s1_era, front; stand_-45 -> stand, -45
        yaw = ANG.get(w, int(w) if w.lstrip("-").isdigit() else None)
        out.setdefault(g, {}).setdefault(yaw, a)
    return {g: v for g, v in out.items() if set(v) >= {-45, 0, 45}}  # only full sets: front + both 45°


def team_characters(db, scope: str, era: str | None, typ: str | None) -> list[dict]:
    """Owner 12-04: who can be in a team picture: characters of the filter (非時代 / 時代 + era + type) that have at
    least one full approved angle set (front + left 45 + right 45)."""
    e = None
    if scope == "era":
        e = EraRepo(db).by_code(Era, era or "")                      # the chosen era
        if e is None or not typ:
            raise AppError(400, "team.bad_filter", "請選時代和類型")
    rows = EraRepo(db).characters(e.id if e else None, typ or "")
    pics: dict = {}
    for col in {c for _, c, _ in rows}:                              # one query per column
        for a in AssetRepo(db).angle_pics(col, [i for i, c, _ in rows if c == col]):
            pics.setdefault(getattr(a, col), []).append(a)
    out = []
    for i, _, d in rows:
        s = _sets(pics.get(i, []))
        if s:                                                        # owner: only those with front + 2x45
            out.append({"id": i, "name": d.get("name") or {},
                        "sets": {g: {str(y): str(a.id) for y, a in v.items()} for g, v in s.items()}})
    return out


def team(db, ids: list[str], layout: str, sets: list[str]) -> dict:
    """One team picture of any characters (owner 12-04: maids, figs, rifts, mixed); slot i = ids[i] in its angle set
    sets[i] (e.g. s1_era, stand) at the slot's angle; only approved pictures, never generate here."""
    d = json.loads(TEAM.read_text(encoding="utf-8"))                 # layouts
    lay = next((l for l in d["team_layouts"] if l["code"] == layout), None)   # the chosen layout
    if lay is None:
        raise AppError(404, "team.no_layout", "沒有這個版面")
    if len(ids) != len(lay["slots"]) or len(sets) != len(ids):       # one character + one set per slot
        raise AppError(400, "team.bad_count", f"這個版面要選 {len(lay['slots'])} 位")
    if len(set(ids)) != len(ids):                                    # different characters
        raise AppError(400, "team.same_maid", "同一位不能選兩次")
    slots, missing = [], []
    for cid, set_name, sl in zip(ids, sets, lay["slots"]):
        who = EraRepo(db).character_of(cid)                          # {maid_id | fig_id | rift_id: cid}
        col = next(iter(who), None)
        full = _sets(AssetRepo(db).angle_pics(col, [cid])) if col else {}
        src = (full.get(set_name) or {}).get(sl["body_yaw"])         # this character's picture at the slot's angle
        if src is None:
            missing.append(f"{cid}：{set_name} {sl['body_yaw']}°"); continue
        slots.append({"character_id": cid, "src": src.path, "asset_id": str(src.id), "variant": src.variant,
                      "pass_prompt": _her_words(src)})               # any character: maid / fig / rift id (owner 12-04)
    if missing:                                                      # never generate here: approve the angle pictures first
        raise AppError(409, "team.no_pose_picture", "這些角色缺少核准的角度圖：" + "、".join(missing))
    return {"queued": _push({"id": str(uuid7()), "kind": "team", "compose_only": True, "layout": lay, "slots": slots,
                             "trigger": setting.get(db, "new_maid_prompt").split(",")[0].strip(),   # the LoRA trigger word
                             "pass_negative": setting.get(db, "new_maid_negative")}, front=True)}   # the whole-picture 2.5D; owner 12-04: teams first


POSES = GLOBAL / "poses" / "pose_sets.json"                          # stand / fight sets (owner 11-29)


def _outfit_info(o, worn: bool) -> dict | None:                       # owner 11-29: every step gets her outfit (photo + words)
    """worn: the picture AnyPose starts from already wears it, so no extra outfit photo (it pulled her back to that pose)."""
    return {"code": o.code, "words": o.description or "", "photo": o.reference_path, "worn": worn} if o is not None else None


def pose_sets() -> list[dict]:                                       # for the admin page
    return [{"code": p["code"], "name": p["name"], "yaws": p["yaws"]} for p in json.loads(POSES.read_text(encoding="utf-8"))["pose_sets"]]


def poses(db, maid_ids: list[str], set_code: str, outfit_code: str | None = None,
          main: bool = False, src_id: uuid.UUID | None = None, yaws: list[int] | None = None) -> dict:   # src_id / yaws: 重畫 (owner 12-03)
    """A maid's pose pictures (owner 11-29: every maid gets them, both sides): from her newest approved picture, one per
    yaw of the set, through the 3D base body; each registered pending with variant <set>_<yaw> for the owner to approve.
    Restored 12-04 (owner "restore it then fix it"); no player check: the ticked maids are the maids (maid_id)."""
    ps = next((p for p in json.loads(POSES.read_text(encoding="utf-8"))["pose_sets"] if p["code"] == set_code), None)
    if ps is None:
        raise AppError(404, "pose.no_set", "沒有這個姿勢組")
    if main:                                                         # owner 11-29: a new main picture = the set's front view only
        ps = {**ps, "yaws": [0]}
    if yaws:                                                         # 重畫: only the angles asked for (owner 12-03)
        ps = {**ps, "yaws": [y for y in ps["yaws"] if y in yaws]}
    if not 1 <= len(maid_ids) <= MAX_MAIDS:
        raise AppError(400, "render.bad_count", f"請勾選 1 到 {MAX_MAIDS} 位女僕")
    jobs, skipped = [], []
    for mid in maid_ids:
        src = (asset.get(db, src_id) if src_id else                  # 重畫: the picture it was drawn from (owner 12-03)
               next(iter(sorted((a for a in asset.approved(db, maid_id=mid) if not a.variant
                                 and (outfit_code is None or a.outfit_code == outfit_code)),   # her main picture in this outfit
                                key=lambda a: a.created_at, reverse=True)), None))   # her newest approved main picture
        if src is None:
            skipped.append(str(mid)); continue
        jobs.append(_push({"id": str(uuid7()), "kind": "poses", "maid_id": str(mid), "src": src.path, "src_asset_id": str(src.id),
                           "set": ps, "prompt": _her_words(src), "negative": setting.get(db, "new_maid_negative"),
                           "src_outfit_kind": src.outfit_kind,           # pose pictures wear her source picture's clothes (0032)
                           "src_outfit_code": src.outfit_code,           # and its outfit (0033)
                           "main": main,                                 # registered as a main picture (no variant)
                           "outfit": _outfit_info(MaidRepo(db).outfit(src.outfit_code) if src.outfit_code else None, True),   # her source wears it ('casual': none)
                           **_three_d(db)}))                         # AnyPose + head-kept 2.5D settings
    return {"queued": jobs, "skipped": skipped}


def to_front(figure_ids: list[str]) -> dict:
    """Owner 12-01 (maids first): move the waiting jobs of these era characters to the head of the queue, in their
    current order. Jobs being drawn are not touched."""
    r = get_redis()
    want = set(figure_ids)
    raw = r.lrange(QUEUE, 0, -1)                                     # waiting jobs, in order
    mine = [x for x in raw if (j := json.loads(x)).get("figure_id") in want or j.get("kind") in want]   # theirs (or a job kind, e.g. team), in order
    for x in mine:
        r.lrem(QUEUE, 1, x)                                          # out of its place
    for x in reversed(mine):
        r.lpush(QUEUE, x)                                            # to the head, order kept
    return {"moved": len(mine), "queued": r.llen(QUEUE)}


def figure_jobs(era_code: str) -> dict:
    """Owner 12-01 (recent page): this era's character jobs waiting, being drawn and failed, from the queue keys."""
    r = get_redis()
    waiting = [json.loads(x) for x in r.lrange(QUEUE, 0, -1)]        # in order: the next one first
    pos = {j.get("id"): i for i, j in enumerate(waiting)}            # place in the queue
    meta = {k: json.loads(v) for k, v in r.hgetall(META).items()}    # summaries of jobs queued since 12-01
    run = {j.get("id") for j in _running(r)}
    out = []
    for j in waiting:
        if j.get("kind") == "figure" and j.get("era") == era_code:
            out.append({"job": j["id"], "state": "queued", "ahead": pos[j["id"]], "figure_id": j["figure_id"],
                        "variant_outfit": j.get("variant_outfit"), "set": (j.get("set") or {}).get("code"), "yaws": (j.get("set") or {}).get("yaws")})
    for i in run:
        m = meta.get(i) or {}
        if m.get("era") in (era_code, None):
            out.append({"job": i, "state": "running", "figure_id": m.get("figure_id"), "variant_outfit": m.get("variant_outfit"),
                        "set": (m.get("set") or {}).get("code"), "yaws": (m.get("set") or {}).get("yaws")})
    for x in r.lrange(FAILED, -200, -1):                             # the latest failures
        j = json.loads(x)
        if j.get("kind") == "figure" and j.get("era") == era_code:
            out.append({"job": j.get("id"), "state": "failed", "error": j.get("error"), "figure_id": j.get("figure_id"),
                        "variant_outfit": j.get("variant_outfit"), "set": (j.get("set") or {}).get("code"), "yaws": (j.get("set") or {}).get("yaws")})
    for j in out:                                                    # owner 12-01: time column; uuid7 ids carry their ms
        try:
            j["queued_at"] = int(j["job"].replace("-", "")[:12], 16)   # first 48 bits = unix ms when it was queued
        except (AttributeError, ValueError):
            j["queued_at"] = None
    return {"jobs": out}


def slot_name(vo: str, ps: dict, yaw: int) -> str:                  # owner 12-03: one job angle -> its slot name (worker + queue check)
    named = (ps.get("slot_names") or {}).get(str(yaw))               # e.g. fight_b: -30 -> fight_l
    mid = "" if ps["code"] == "stand" else f"{ps['code']}_"          # stand has no pose word
    return f"{vo}_{named}" if named else f"{vo}_{mid}{ {0: 'front', -45: 'l45', 45: 'r45'}.get(yaw, yaw) }"


def queued_slots(figure_id: str) -> set[str]:                        # owner 12-03: this character's slots waiting or being drawn
    r = get_redis()                                                  # the queue lives here
    jobs = [json.loads(x) for x in r.lrange(QUEUE, 0, -1)]           # waiting jobs (whole job)
    meta = {k: json.loads(v) for k, v in r.hgetall(META).items()}    # summaries (kept after a job ends)
    jobs += [meta[j["id"]] for j in _running(r) if j.get("id") in meta]   # being drawn now
    return {slot_name(j["variant_outfit"], j["set"], y) for j in jobs
            if j.get("figure_id") == figure_id and j.get("variant_outfit") and j.get("set") for y in j["set"].get("yaws") or []}


def clear_failed(job_ids: list[str]) -> dict:
    """Owner 12-01: drop these failed jobs from the failed list (the renders page button); other failures stay."""
    r = get_redis()
    want = set(job_ids)                                              # exactly the ids the page showed
    n = 0                                                            # records removed
    for x in r.lrange(FAILED, 0, -1):                                # every failure record
        if json.loads(x).get("id") in want:
            n += r.lrem(FAILED, 1, x)                                # remove that one record
    return {"cleared": n}


def drop_queued(figure_ids: list[str]) -> dict:
    """Owner 12-01: take the waiting jobs of these era characters off the queue (their words changed). Jobs being
    drawn are not touched (gpu_mgmt rule: cancel queued only)."""
    r = get_redis()
    want = set(figure_ids)
    n = 0
    for x in r.lrange(QUEUE, 0, -1):                                 # waiting jobs
        j = json.loads(x)
        if j.get("figure_id") in want:
            n += r.lrem(QUEUE, 1, x)                                 # off the queue
            r.hdel(META, j.get("id"))                                # and its summary
    return {"dropped": n, "queued": r.llen(QUEUE)}


def landmark_25d(db, metro_id: str) -> dict:
    """產生 2.5D (owner 12-03): one job per 2.5D landmark of this metro, on the shared render queue."""
    wf = workflow.active(db, "landmark_25d")                          # the workflow in use (graph + config + card)
    todo = [x for x in metro.gen_list(db, metro_id) if x.get("photo")]   # a landmark without a photo cannot be drawn
    if not todo:
        raise AppError(400, "landmark.nothing", "這個都市沒有可產圖的 2.5D 地標（要有照片）")
    ids = []
    for x in todo:                                                    # one picture each
        jid = str(uuid7())                                            # job id
        _push({"id": jid, "kind": "landmark", "metro": metro_id, "landmark": x["id"],   # whose picture
               "name": (x.get("name") or {}).get("en") or "landmark",   # {name} in the prompt (owner 12-03: names the subject)
               "keep": x.get("gen_keep") or "",                     # {keep}: what must stay (owner 12-04); empty = nothing added
               "lawn": x.get("gen_lawn") or wf["config"]["lawn"],   # {lawn}: this landmark's lawn, else the workflow's default
               "photo": x["photo"], "wf": wf, "seed": random.randrange(1, 2**31)})      # the photo URL, the workflow, a fresh seed
        ids.append(jid)
    return {"jobs": ids}                                              # the page polls landmark_status


def landmark_status(db, metro_id: str) -> dict:
    """Per landmark of this metro: queued / running / failed (error type) + its pictures (newest first)."""
    r = get_redis()
    mine = lambda j: j.get("kind") == "landmark" and j.get("metro") == metro_id   # noqa: E731 - this metro's landmark jobs
    queued = {j["landmark"] for j in map(json.loads, r.lrange(QUEUE, 0, -1)) if mine(j)}    # waiting
    running = {j["job"]["landmark"] for j in map(json.loads, r.hvals(CURRENT)) if mine(j.get("job") or {})}   # drawing now
    failed = {j["landmark"]: j.get("error") for j in map(json.loads, r.lrange(FAILED, 0, -1)) if mine(j)}     # last error type
    out = {}
    for x in metro.gen_list(db, metro_id):                            # every 2.5D landmark of the row
        pics = asset.landmark_pictures(db, metro_id, x["id"])         # done ones
        st = "running" if x["id"] in running else "queued" if x["id"] in queued else \
             "failed" if x["id"] in failed and not pics else "done" if pics else "none"
        out[x["id"]] = {"state": st, "error": failed.get(x["id"]) if st == "failed" else None,   # an old failure is not shown on a finished one
                        "pictures": pics, "image": x.get("image")}
    return out


def landmark_front(metro_id: str, landmark_id: str) -> dict:
    """Owner 12-03: move this landmark's waiting 2.5D job to the head of the render queue (others' jobs keep their order)."""
    r = get_redis()
    for raw in r.lrange(QUEUE, 0, -1):                               # every waiting job, in order
        j = json.loads(raw)
        if j.get("kind") == "landmark" and j.get("metro") == metro_id and j.get("landmark") == landmark_id:   # only a landmark job
            if r.lrem(QUEUE, 1, raw):                                # taken out (0 = a loop just took it: nothing to move)
                r.lpush(QUEUE, raw)                                  # the worker pops from the head (blpop): next up
            return {"moved": j["id"]}
    raise AppError(404, "landmark.not_queued", "這個地標沒有在排隊")
