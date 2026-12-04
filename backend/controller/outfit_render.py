"""Admin renders, queued in Redis and run one by one by worker/render.py through gpu_mgmt; each result is registered
as a pending asset.
- new outfit: Qwen-Image-Edit-2511 redraws a maid's approved full-body picture in a new outfit (text, plus an
  optional uploaded uniform photo); prompt = setting `outfit_render_prompt`, graph templates/render/outfit_edit.json;
  then the 2.5D pass (templates/render/style_25d.json, prompt = settings `new_maid_prompt` / `new_maid_negative`).
- new maids (owner 2026-11-24 "[input]*4 new maids"): add_roll puts 4 maids into the DB per set, then one picture
  each with Anima + our LoRA; prompt = settings `new_maid_prompt` / `new_maid_negative`, graph templates/render/new_maid.json."""
from __future__ import annotations                                   # type hints as text

import json                                                          # queue entries
import random                                                        # an era maid's persona: any of the 4
import string                                                        # A-Za-z for new ids
import uuid                                                          # ids
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, maid, metro, player, setting, workflow   # pictures, the pool, 2.5D landmarks, a valid player, prompt templates, workflows

from model.era import Era, EraRepo                                   # the era, its sites and Events (reads through EraRepo)
from model.maid import Maid, MaidRepo                                # her traits; reads through MaidRepo
from core.redis import get_redis                                     # the queue
from helper.errors import AppError                                   # {"code","message"} errors
from provider import personas                                        # seeds, the uniform text

QUEUE = "render:outfit"                                              # Redis list the worker pops from (both kinds)
FAILED = "render:outfit:failed"                                      # jobs that failed (worker writes, page counts)
CURRENT = "render:outfit:running"                                    # hash job id -> {id, kind}: jobs being drawn now (owner 11-29: several loops)
UPLOADS = "uploads"                                                  # subfolder of ASSET_ROOT for uniform photos
ERAS = Path(__file__).resolve().parents[1] / "data" / "eras"         # era.json templates (codes, no ids)
MAX_MAIDS = 50                                                       # one outfit request at most
MAX_SETS = 25                                                        # one new-maid request at most (= 100 maids)


def _three_d(db) -> dict:                                            # owner 11-29: every maid picture goes through the 3D base body
    return {"pose_3d": workflow.active(db, "pose_3d"), "pass_25d_head": workflow.active(db, "pass_25d_head")}   # AnyPose + head-kept 2.5D


META = "render:figure:meta"                                          # hash job id -> its summary (owner 12-01: recent page shows drawing jobs too)


def _push(job: dict) -> str:                                         # one job onto the queue
    if job.get("kind") == "figure":                                  # era characters: keep a summary while it is drawn
        get_redis().hset(META, job["id"], json.dumps({k: job.get(k) for k in ("id", "era", "figure_id", "variant_outfit", "set")}
                                                     | {"queued_at": int(__import__("time").time() * 1000)}, ensure_ascii=False))
    get_redis().rpush(QUEUE, json.dumps(job, ensure_ascii=False))    # the worker takes it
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


def enqueue(db, maid_ids: list[uuid.UUID], outfit_text: str, ref_path: str | None, player_id: uuid.UUID | None = None,
            ref_mode: str = "strict", era: str | None = None, suit_kind: str | None = None,
            suit_id: str | None = None, outfit_code: str | None = None,
            src_id: uuid.UUID | None = None) -> dict:                # new outfit, one job per maid; ref_mode: strict / loose; src_id: 重畫 from this picture (owner 12-03)
    text = (outfit_text or "").strip()                               # the outfit description
    outfit = None                                                    # a chosen game.outfit (Outfits tab, owner 11-29)
    if outfit_code:                                                  # its words and photo
        outfit = MaidRepo(db).outfit(outfit_code)
        if outfit is None or not outfit.active:
            raise AppError(404, "outfit.not_found", "沒有這套服裝，或它沒有啟用")
        text = text or (outfit.description or "")                    # typed words win; else the outfit's own
        ref_path = ref_path or outfit.reference_path                 # its reference photo
        if outfit.kind == "battle_suit":                             # owner 11-29: a battle suit is inspired by its photo, never a copy
            ref_mode = "loose"
    if era:                                                          # wear a suit of any era (owner 11-29)
        e = EraRepo(db).by_code(Era, era)                            # stored era.json (game.era.data)
        pool = ((((e and e.data) or {}).get("universe") or {}).get("maid") or {}).get("traits_pool", {}).get("female", {}).get(suit_kind or "", [])
        s = next((x for x in pool if x.get("id") == suit_id), None)  # that suit
        if s is None:
            raise AppError(404, "era.no_suit", "這個時代沒有這套衣服")
        text = s["inner"]                                            # its words replace outfit_text
    if not text and not ref_path:                                    # nothing to change into
        raise AppError(400, "render.no_outfit", "請填新服裝，或選一套制服或戰鬥服")
    if not 1 <= len(maid_ids) <= MAX_MAIDS:                          # at least one, not too many
        raise AppError(400, "render.bad_count", f"請勾選 1 到 {MAX_MAIDS} 位女僕")
    if ref_path and asset.root() not in Path(ref_path).resolve().parents:   # only our own files (uploads, or a maid picture as an outfit photo)
        raise AppError(400, "render.bad_ref", "參考照片不是這裡的檔案")
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    for mid in maid_ids:                                             # every ticked maid must be this player's
        mm = MaidRepo(db).get(mid)
        if mm is None or mm.player_id != pid:
            raise AppError(404, "maid.not_found", "這位玩家沒有這位女僕")
    key = "outfit_render_prompt_loose" if ref_path and ref_mode == "loose" else "outfit_render_prompt"   # loose only with a photo
    if outfit is not None and outfit.kind == "battle_suit":          # owner 11-29: battle suits never copy their photo
        key = "outfit_render_prompt_battle"
    template = setting.get(db, key)                                  # strict: "Dress the woman in image 1 in {outfit}. ..."
    pass_prompt, pass_neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # the 2.5D pass (as new maids)
    jobs, skipped = [], []                                           # queued, and maids without a picture
    for mid in maid_ids:                                             # each selected maid
        src = (asset.get(db, src_id) if src_id else                  # 重畫: the picture it was drawn from (owner 12-03)
               next(iter(sorted(asset.approved(db, maid_id=mid), key=lambda a: a.created_at, reverse=True)), None))   # newest approved
        if src is None:                                              # nothing to edit
            skipped.append(str(mid))                                 # reported, not an error
            continue
        m = MaidRepo(db).get(mid)                                        # her traits for the 2.5D pass
        look = _look_text(((m.data or {}).get("traits") or {}).get("look") or {}) if m else ""   # her look codes in English (0020: data)
        jobs.append(_push({"id": str(uuid7()), "kind": "outfit", "maid_id": str(mid), "src": src.path, "ref": ref_path,
                           "prompt": template.format(outfit=text or "the outfit shown in image 2"),   # the edit
                           "pass_prompt": pass_prompt.format(look=look, uniform=text or "her new outfit"),   # 2.5D pass
                           "pass_negative": pass_neg,
                           "outfit_code": outfit.code if outfit else None, "outfit_kind": outfit.kind if outfit else None,   # which outfit (record)
                           "outfit": _outfit_info(outfit, True),     # every step gets it (owner 11-29); AnyPose starts from the edited picture
                           "pass_hires": workflow.active(db, "pass_25d").get("config"), **_three_d(db)}))   # one job; hi-res of the 2.5D pass (owner 11-29)
    return {"queued": jobs, "skipped": skipped}                      # what happened


GLOBAL = Path(__file__).resolve().parents[1] / "data" / "global"     # traits.json, maids.json, personas/maid.json
E4 = {"en": "", "ja": "", "zh_tw": "", "zh_cn": ""}                  # no name source yet: empty in 4 languages


def _g(name: str) -> dict:                                           # one global data file
    return json.loads((GLOBAL / name).read_text(encoding="utf-8"))


def _look_text(look: dict) -> str:                                   # look codes -> English words of global/traits.json
    opts = _g("traits.json")["female"]["look"]                       # key -> options
    return ", ".join(o["en"] for k, v in look.items() for o in opts.get(k, []) if o["id"] == v and o.get("en"))


def _new_id() -> str:                                                # 12 letters A-Za-z, mixed case (owner 11-28)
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
        m = MaidRepo(db).by_data_id(c["id"])
        if m is not None:
            m.data = {**(m.data or {}), "name": c["name"]}           # a new dict: JSONB is saved
            MaidRepo(db).commit()
        done.append({"id": c["id"], "name": c["name"]["zh_tw"], "db": m is not None})
    (GLOBAL / "maids.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"named": done}


def global_maids(db, count: int, outfit_text: str = "", player_id: uuid.UUID | None = None, date=None,
                 headshot: dict | None = None) -> dict:              # owner 12-02: a head-shot maid's photo goes with her first job
    """count maids not in any era: same fields as an era regular maid, every value picked from global/traits.json,
    the normal pool of global/maids.json ({season: {city: [suit]}}, owner 12-01), global/personas/maid.json and the
    settings; stored whole in game.maid.data; then her first picture: look + persona expression + her normal outfit of
    the season of `date` (setting season_months; no date: any of her seasons); outfit_text overwrites the outfit."""
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    g = _g("maids.json")                                             # the source, as era.json for era maids
    looks, pool = g["traits_pool"]["female"]["look"], g["traits_pool"]["female"]["normal"]   # options of this file
    personas = _g("personas/maid.json")["personas"]                  # every maid has a persona
    lvl, (lo, hi), sta = (setting.get(db, k) for k in ("new_maid_level", "new_stat_range", "stamina_initial"))
    prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings
    months = setting.get(db, "season_months")                        # {"spring": [3, 4, 5], ...} from settings, never in code
    season = next((s for s, ms in months.items() if date.month in ms), None) if date else None   # date given -> its season
    jobs, made = [], []
    for _ in range(count):
        suits = {s: random.choice([x for c in cities.values() for x in c])   # owner 12-01: one outfit per season, from any city
                 for s, cities in pool.items() if any(cities.values())}
        suit = suits.get(season) or random.choice(list(suits.values()))     # her first picture: that season's outfit, else any season
        c = {"id": _new_id(), "name": _pick_name(g), "nickname": dict(E4), "persona": random.choice(personas),
             "level": lvl["reg_maid"], "stats": {**{k: random.randint(lo, hi) for k in ("strength", "intelligence", "endurance")}, "stamina": sta},
             "traits": {"look": {k: random.choices(v, weights=[o.get("weight", 1) for o in v])[0]["id"]   # by weight (default 1)
                                 for k, v in looks.items()},
                        "normal": {s: {"suit": True, "id": x["id"]} for s, x in suits.items()}},   # {season: {suit, id}}
             "media": {"normal": {"images": [], "videos": []}, "uniform": {"images": [], "videos": []}}}
        m = Maid(kind="persona", status="pending", player_id=pid, data=c)   # no era, no site / Event
        MaidRepo(db).add(m); MaidRepo(db).commit()                   # through the Repo (MVC)
        look = ", ".join(x for x in (_look_text(c["traits"]["look"]), c["persona"]["expression"]["en"]) if x)
        jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                           "hires": workflow.active(db, "maid_base").get("config"), **_three_d(db),   # hi-res of the first picture (owner 11-29)
                           "prompt": prompt.format(look=look, uniform=outfit_text.strip() or suit["inner"]),
                           **({"headshot": headshot} if headshot else {})}))   # owner 12-02: the worker then puts her head on it
        made.append(str(m.id))
        g["list"].append(c)                                          # the JSON keeps every maid, as era.json
    (GLOBAL / "maids.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # written back
    return {"maids": made, "queued": jobs}


def new_maids(db, sets: int, player_id: uuid.UUID | None = None) -> dict:                                # sets x 4 new maids: DB first, then a picture each
    if not 1 <= sets <= MAX_SETS:                                    # 1 .. 25 sets
        raise AppError(400, "render.bad_sets", f"組數請填 1 到 {MAX_SETS}")
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings
    uniform = personas.gen().load("personas.json")["shared"]["uniform"]["en"]   # the association uniform
    jobs, made = [], []                                              # queued jobs, new maid ids
    for _ in range(sets):                                            # one roll_set per set
        for m in maid.add_roll(db, personas.new_seed(), player_id=pid):   # 4 maids of this player, in game.maid + maid.json
            look = personas.gen().look_prompt({"look": m.look, **m.profile})   # planning team's wording: age, face, brows, "… hair", expression
            made.append(str(m.id))                                   # reported
            jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                               "hires": workflow.active(db, "maid_base").get("config"), **_three_d(db),   # hi-res of the first picture (owner 11-29)
                               "prompt": prompt.format(look=look, uniform=uniform)}))   # her picture
    return {"maids": made, "queued": jobs}                           # what happened


def era_maids(db, era_code: str, player_id: uuid.UUID | None, site: str | None = None, event: str | None = None,
              maid_id: uuid.UUID | None = None) -> dict:
    """One player's era maids (CC 11-27): every maid belongs to a player + era. Scope: site / event (8-letter sid)
    = the regular maids (era.json maids.list) of that site / Event; neither = the whole era, regular + figure maids;
    maid_id = draw that player's existing era maid again (same traits, clothes from her pool; the old picture stays).
    Maids the player already has are skipped. Each new maid: add_roll with the template's traits, any of the 4 personas.
    Pools: regular maid: normal = outfit.normal, battle = outfit.battle_suits ("for": "maid");
    figure maid: normal = her outfit.figures.<code> + outfit.normal, battle = the same outfit.battle_suits.
    Base portrait: regular maid one of outfit.normal by its weight; figure maid her own outfit.figures.<code>.en.
    Negative + outfit.dress_code.negative. No maid normal / battle suits in era.json: nothing is made (409);
    a figure maid without her outfit is skipped."""
    if sum(x is not None for x in (site, event, maid_id)) > 1:       # one scope at a time
        raise AppError(400, "era.scope", "site、event、maid_id 只能帶其中一個")
    path = ERAS / era_code / "era.json"                              # the template
    era = EraRepo(db).by_code(Era, era_code)                         # seeded through PUT /eras
    if era is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    player_id = player.get(db, player_id, active=True).id            # a valid player (None: the super player)
    e = json.loads(path.read_text(encoding="utf-8"))                 # codes only
    prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings
    outfit = e.get("outfit") or {}                                   # normal + battle_suits + dress_code + figures
    neg = ", ".join(x for x in (neg, (outfit.get("dress_code") or {}).get("negative")) if x)   # + the era's clothing negative
    normal = [x for x in outfit.get("normal") or [] if x.get("for") == "maid"]   # everyday pool for maids
    battle = [x for x in outfit.get("battle_suits") or [] if x.get("for") == "maid"]   # battle pool for every maid
    if not normal or not battle:                                     # both pools required, never guess clothes
        raise AppError(409, "era.no_outfit", "era.json 的 outfit.normal 或 outfit.battle_suits 沒有給女僕的服裝")
    figs = outfit.get("figures") or {}                               # figure maids' own outfit and age
    jobs, made, pools = [], [], {}                                   # queued jobs, new maid ids, each maid's pools

    def draw(m: Maid) -> None:                                       # one picture of an era maid, by her pools
        fo = figs.get(m.famous_code) if m.famous_code else None      # a figure maid: her own outfit and age
        age = {"age": fo["age"]} if fo and fo.get("age") else {}      # her age from era.json, else her persona's
        look = personas.gen().look_prompt({"look": m.look, **m.profile, **age})   # planning team's wording
        if fo:                                                       # figure maid: her outfit from era.json
            pools[str(m.id)] = {"normal": [m.famous_code] + [x["id"] for x in normal], "battle": [x["id"] for x in battle]}
            suit, wear = None, fo["en"]                              # base portrait: her own outfit
        else:                                                        # regular maid: one of the era's normal clothes
            pools[str(m.id)] = {"normal": [x["id"] for x in normal], "battle": [x["id"] for x in battle]}
            s = random.choices(normal, weights=[x.get("weight", 1) for x in normal])[0]   # by era.json's own weights
            suit, wear = s["id"], s["en"]
        jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                           "hires": workflow.active(db, "maid_base").get("config"), **_three_d(db),   # hi-res of the first picture (owner 11-29)
                           "suit": suit, "prompt": prompt.format(look=look, uniform=wear)}))   # her era outfit

    if maid_id is not None:                                          # draw her again
        m = MaidRepo(db).get(maid_id)                                # this player's maid of this era?
        if m is None or m.player_id != player_id or m.era_id != era.id:   # only this player's maid of this era
            raise AppError(404, "maid.not_found", "這位玩家在這個時代沒有這位女僕")
        if m.famous_code and not (figs.get(m.famous_code) or {}).get("en"):   # her outfit was removed from era.json
            raise AppError(409, "era.no_outfit", "era.json 沒有這位人物女僕的服裝")
        draw(m)
        return {"maids": [], "redrawn": str(m.id), "queued": jobs, "pools": pools, "skipped_no_outfit": []}
    sid_site = sid_event = None                                      # the asked site / Event
    if site is not None:
        sid_site = EraRepo(db).site_by_sid(era.id, site)             # the asked site, in this era
        if sid_site is None:
            raise AppError(404, "site.not_found", "這個時代沒有這個地點")
    if event is not None:
        sid_event = EraRepo(db).event_by_sid(era.id, event)          # the asked Event, in this era
        if sid_event is None:
            raise AppError(404, "event.not_found", "這個時代沒有這個 Event")
    keys = personas.gen().load("traits.json")["attributes"]          # trait keys of the template
    arcs = [p["archetype"] for p in personas.gen().load("personas.json")["personas"]]   # the 4 personas
    todo = []                                                        # (trait codes, site_id, event_id, famous_code)
    for x in (e.get("maids") or {}).get("list") or []:               # one per Event
        st = EraRepo(db).site_in_era(era.id, x["site"])              # her site, by its code in this era
        ev = st and EraRepo(db).event_by_no(st.id, x["event_no"])     # her Event, by its number
        if ev is None:
            raise AppError(409, "era.no_event", f"找不到 Event：{x['site']} #{x['event_no']}")
        if (sid_site and st.id != sid_site.id) or (sid_event and ev.id != sid_event.id):   # outside the scope
            continue
        if not MaidRepo(db).has_event_maid(player_id, ev.id):        # one per player + Event
            todo.append((x, st.id, ev.id, None))                     # this player has none for this Event yet
    if sid_site is None and sid_event is None:                       # the whole era: figure maids too
        for code, f in (e.get("figures") or {}).items():
            if isinstance(f, dict) and f.get("maid") and not MaidRepo(db).has_figure_maid(player_id, era.id, code):   # one per player + era + figure
                todo.append((f["maid"], None, None, code))
    lacking = [c for *_, c in todo if c and not (figs.get(c) or {}).get("en")]   # a figure maid without her outfit
    todo = [t for t in todo if t[3] not in lacking]                  # skip only her; never pick clothes for her
    for src, site_id, event_id, famous_code in todo:
        arc = random.choice(arcs)                                    # any of the 4 personas
        codes = {k: v for k, v in src.items() if k in keys}          # the 15 trait codes, checked by add_roll
        m = maid.add_roll(db, personas.new_seed(), {arc: codes}, keep=arc, era_id=era.id, event_id=event_id,
                          famous_code=famous_code, height_cm=src.get("height_cm"),
                          player_id=player_id, site_id=site_id)[0]   # + her cm from era.json, her player and site
        made.append(str(m.id))                                       # reported
        draw(m)
    return {"maids": made, "queued": jobs, "pools": pools, "skipped_no_outfit": lacking}   # + each maid's pools


GROUPS = {"maid": ("new_maid", "outfit"), "custom": ("poses", "team", "figure"), "landmark": ("landmark",)}   # which admin tab each job kind belongs to (+ 地標, world map tab)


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


def _outfit_info(o, worn: bool) -> dict | None:                       # owner 11-29: every step gets her outfit (photo + words)
    """worn: the picture AnyPose starts from already wears it, so no extra outfit photo (it pulled her back to that pose)."""
    return {"code": o.code, "words": o.description or "", "photo": o.reference_path, "worn": worn} if o is not None else None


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
        mm = MaidRepo(db).get(uuid.UUID(mid))
        if mm is not None and mm.player_id == pid:                   # this player's maids only
            out.append({"maid_id": mid, "variants": sorted(vs)})
    return out


def team(db, maid_ids: list[uuid.UUID], layout: str, turns: list[str | None] | None = None, player_id: uuid.UUID | None = None,
         outfit_code: str | None = None) -> dict:
    """One team picture (owner 11-29: only approved pictures, never generate here): each slot takes the maid's newest
    approved picture of the slot's pose variant (<pose_set>_<body_yaw>), pasted by the layout, then the whole-picture 2.5D."""
    d = json.loads(TEAM.read_text(encoding="utf-8"))                 # layouts
    lay = next((l for l in d["team_layouts"] if l["code"] == layout), None)   # the chosen layout
    if lay is None:
        raise AppError(404, "team.no_layout", "沒有這個版面")
    if len(maid_ids) != len(lay["slots"]):                           # one maid per slot
        raise AppError(400, "team.bad_count", f"這個版面要選 {len(lay['slots'])} 位女僕")
    if len(set(maid_ids)) != len(maid_ids):                          # four different maids
        raise AppError(400, "team.same_maid", "同一位女僕不能選兩次")
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    slots, missing = [], []                                          # one per slot; maids without the picture
    for mid, sl in zip(maid_ids, lay["slots"]):
        mm = MaidRepo(db).get(mid)                                   # must be this player's
        if mm is None or mm.player_id != pid:
            raise AppError(404, "maid.not_found", "這位玩家沒有這位女僕")
        variant = f"{sl['pose_set']}_{sl['body_yaw']}"               # e.g. stand_-35
        src = next(iter(sorted((a for a in asset.approved(db, maid_id=mid) if a.variant == variant
                                and (outfit_code is None or a.outfit_code == outfit_code)),   # only this outfit when one is picked
                               key=lambda a: a.created_at, reverse=True)), None)   # her newest approved picture of this pose
        if src is None:
            missing.append(f"{(mm.data or {}).get('id') or mid}：{variant}" + (f"（{outfit_code}）" if outfit_code else ""))
            continue
        slots.append({"maid_id": str(mid), "src": src.path, "asset_id": str(src.id), "variant": variant,
                      "pass_prompt": _her_words(src)})               # her own words (for the record)
    if missing:                                                      # never generate here: approve the pose pictures first
        raise AppError(409, "team.no_pose_picture", "這些女僕缺少核准的姿勢圖：" + "、".join(missing))
    return {"queued": _push({"id": str(uuid7()), "kind": "team", "compose_only": True, "layout": lay, "slots": slots,
                             "outfit_code": outfit_code,             # the outfit everyone wears (record)
                             "trigger": setting.get(db, "new_maid_prompt").split(",")[0].strip(),   # the LoRA trigger word
                             "pass_negative": setting.get(db, "new_maid_negative")})}   # the whole-picture 2.5D


POSES = GLOBAL / "poses" / "pose_sets.json"                          # stand / fight sets (owner 11-29)


def pose_sets() -> list[dict]:                                       # for the admin page
    return [{"code": p["code"], "name": p["name"], "yaws": p["yaws"]} for p in json.loads(POSES.read_text(encoding="utf-8"))["pose_sets"]]


def poses(db, maid_ids: list[uuid.UUID], set_code: str, player_id: uuid.UUID | None = None, outfit_code: str | None = None,
          main: bool = False, src_id: uuid.UUID | None = None, yaws: list[int] | None = None) -> dict:   # src_id / yaws: 重畫 (owner 12-03)
    """A maid's pose pictures (owner 11-29: every maid gets them, both sides): from her newest approved picture, one per
    yaw of the set, through the 3D base body; each registered pending with variant <set>_<yaw> for the owner to approve."""
    ps = next((p for p in json.loads(POSES.read_text(encoding="utf-8"))["pose_sets"] if p["code"] == set_code), None)
    if ps is None:
        raise AppError(404, "pose.no_set", "沒有這個姿勢組")
    if main:                                                         # owner 11-29: a new main picture = the set's front view only
        ps = {**ps, "yaws": [0]}
    if yaws:                                                         # 重畫: only the angles asked for (owner 12-03)
        ps = {**ps, "yaws": [y for y in ps["yaws"] if y in yaws]}
    if not 1 <= len(maid_ids) <= MAX_MAIDS:
        raise AppError(400, "render.bad_count", f"請勾選 1 到 {MAX_MAIDS} 位女僕")
    pid = player.get(db, player_id, active=True).id
    jobs, skipped = [], []
    for mid in maid_ids:
        mm = MaidRepo(db).get(mid)
        if mm is None or mm.player_id != pid:
            raise AppError(404, "maid.not_found", "這位玩家沒有這位女僕")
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
    mine = [x for x in raw if json.loads(x).get("figure_id") in want]   # theirs, in order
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
        out[x["id"]] = {"state": st, "error": failed.get(x["id"]), "pictures": pics, "image": x.get("image")}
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
