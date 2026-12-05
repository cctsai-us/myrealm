"""Pictures of an era's figures (owner 11-30): one job per figure, drawn by worker/render.py run_figure through the
3D base body (AnyPose + head-kept 2.5D). Words come only from era.json and the settings; missing data = 400."""
from __future__ import annotations                                   # type hints as text

import json                                                          # era.json
import re                                                            # masked era front slot names (owner 12-03)

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, outfit_render, setting, workflow       # his source picture, queued slots, prompt templates, active workflows
from controller.outfit_render import ERAS, _g, _push, _three_d       # era.json folder, global files, the queue, 3D workflows
from helper.errors import AppError                                   # {"code","message"} errors
from model.asset import AssetRepo                                    # figure pictures (reads through AssetRepo)
from model.era import Era, EraRepo                                   # the era must exist (reads through EraRepo)
from model.maid import MaidRepo                                      # uniforms (game.outfit, owner 12-02)

LORA = ("head_only", "none")                                         # where the maid LoRA (mymaid25d) is used


def _look(look: dict) -> str:                                        # "field: en" for every filled field (owner 11-30)
    out = []                                                         # the parts
    for k, v in look.items():                                        # age, height, figure, face ...
        en = (v.get("en") or "").strip() if isinstance(v, dict) else ""   # the English word(s)
        if en and en.lower() != "none":                              # empty or "none": skipped
            out.append(f"{k.replace('_', ' ')}: {en}")               # e.g. "eye shape: long narrow phoenix eyes"
    return ", ".join(out)                                            # one line for {look}


def _find(e: dict, cid: str) -> tuple[str | None, dict | None]:
    """(kind, character) for an era.json id: figure, maid (universe.maid.list) or rift (universe.rift.list)."""
    u = e.get("universe") or {}
    for f in u.get("figure") or []:
        if f["id"] == cid:
            return "figure", f
    for k in ("maid", "rift", "starter"):                            # owner 12-01: era maids, rifts, non-era (starter) maids
        for x in (u.get(k) or {}).get("list") or []:
            if x["id"] == cid:
                return ("maid" if k == "starter" else k), x          # starter maids: same format and pools as era maids
    return None, None


def _who(e: dict, kind: str, c: dict, skip: set | None = None) -> tuple[str | None, str, float | None]:
    """(gender, look words, height cm). Figures: {en} words + cm; maids / rifts: codes looked up in
    universe.<kind>.traits_pool.<gender>.look (en words; height = middle of its cm range)."""
    t = c.get("traits") or {}
    if kind == "figure":
        g = c.get("gender")
        look = (t.get("look") or {}).get(g or "", {})
        v = look.get("height") or {}
        try:
            cm = float(str(v.get("en") if isinstance(v, dict) else v).strip())
        except ValueError:                                           # empty or not a number
            cm = None
        return g, _look(look), cm
    g = "female" if kind == "maid" else c.get("gender")              # era maids are women; rifts carry a gender
    look = t.get("look") or {}
    if kind == "rift":
        look = look.get(g or "") or {}                               # rifts: look.<gender>
    pool = ((((e.get("universe") or {}).get(kind) or {}).get("traits_pool") or {}).get(g or "") or {}).get("look") or {}
    words, cm = [], None
    for key, code in look.items():
        if key in (skip or set()):                                   # owner 12-01: masked rifts get no face words
            continue
        o = next((x for x in pool.get(key) or [] if x.get("id") == code), None)   # the option with this code
        if o is None:
            continue
        en = (o.get("en") or "").strip()
        if "{age}" in en and o.get("years"):                         # age: middle of its years, e.g. [18, 25] -> 22
            en = en.replace("{age}", str(round(sum(o["years"]) / len(o["years"]))))
        if en and code != "none" and en.lower() != "none":
            words.append(f"{key.replace('_', ' ')}: {en}")           # e.g. "hair style: tied in twin tails"
        if key == "height" and o.get("cm"):
            cm = sum(o["cm"]) / len(o["cm"])                         # e.g. [155, 159] -> 157
    return g, ", ".join(words), cm


def _outfit(e: dict, kind: str, c: dict, g: str | None, suit: str, as_maid: bool) -> str:
    """English outfit words for normal / battle_suit; suits from universe.<pool kind>.traits_pool.<gender>.<suit>."""
    t = ((c.get("maid") or {}).get("traits") or {}) if as_maid else (c.get("traits") or {})
    n = t.get(suit) or {}
    if n.get("suit"):                                                # a suit of the era's pool
        pk = "rift" if kind == "rift" else "maid"                    # figure maids and era maids: the maid pool
        pool = ((((e.get("universe") or {}).get(pk) or {}).get("traits_pool") or {}).get(g or "") or {}).get(suit) or []
        n = next((x for x in pool if x.get("id") == n.get("id")), {})
    inner = n.get("inner") or ""
    return (inner.get("en") if isinstance(inner, dict) else inner or "").strip()


GLOBAL_ERA = "global"                                                # owner 12-04: maids not in any era (global/maids.json)


def _source(db, era_code: str) -> tuple[dict, float | None]:
    """(era data, tallest cm). An era: its era.json, tallest = its tallest character (None here: worked out below).
    global: global/maids.json in era.json shape (its traits_pool and list as universe.maid), tallest = the top of its
    tallest height range (owner 12-04: any maid may roll it)."""
    if era_code == GLOBAL_ERA:
        g = _g("maids.json")                                         # pools + every non-era maid
        hs = g["traits_pool"]["female"]["look"].get("height") or []  # the height options
        tall = max((max(o["cm"]) for o in hs if o.get("cm")), default=None)
        return {"universe": {"maid": {"traits_pool": g["traits_pool"], "list": g["list"]}}}, tall
    path = ERAS / era_code / "era.json"                              # the template
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    return json.loads(path.read_text(encoding="utf-8")), None


def render(db, era_code: str, figure_ids: list[str], yaws: list[int] | None, lora: str | None,
           src_asset_id=None, as_maid: bool = False, suit: str = "normal", pose: str = "stand",
           prefix: str = "", mask: int | None = None, wear: dict | None = None,
           outfit_text: str = "", job_extra: dict | None = None) -> dict:   # outfit_text: her outfit words when given (global maids: the season's suit); job_extra: merged into each job (headshot)   # wear: a uniform {code, words, photo, worn} (owner 12-02)          # mask: rift mask level 1..5 (owner 12-01: his 10 rigged glbs)                                 # prefix: s{k}_ / s{k}_nomask_ for era maids and rifts (owner 12-01)   # as_maid: her maid version; suit: normal / battle_suit; pose: a pose set code (owner 12-01)
    e, tall = _source(db, era_code)                                  # the era, or global/maids.json
    lora = lora or setting.get(db, "figure_lora")                    # request (A/B test) or the setting
    if lora not in LORA:
        raise AppError(400, "figure.bad_lora", "lora 只能是 head_only 或 none")
    ps = next((s for s in _g("poses/pose_sets.json")["pose_sets"] if s["code"] == pose), None)   # stand (default), won, lost ...
    if ps is None:
        raise AppError(404, "pose.no_set", "沒有這個姿勢組")
    ys = yaws or ps["yaws"]                                          # e.g. [0] for a test; default -45, 0, 45
    if any(y not in ps["yaws"] for y in ys):                         # only the set's angles
        raise AppError(400, "figure.bad_yaw", f"角度只能是 {ps['yaws']}")
    prompt, neg = setting.get(db, "figure_prompt"), setting.get(db, "figure_negative")   # owner's text (settings)
    m3d, mw, mw25 = None, "", ""                                     # no mask: the pose set's base body
    if mask:                                                         # owner 12-01: body + mask glb of this level, same pose
        rm = next((x for x in _g("rift_masks.json")["rift_masks"] if x["level"] == mask), None)
        if rm is None:
            raise AppError(404, "mask.no_level", "沒有這個面具等級")
        mw = setting.get(db, "rift_mask_words").format(mask=rm["prompt"])   # e.g. "wearing a <mask words> ..." (Qwen AnyPose: reads "no ...")
        mw25 = setting.get(db, "rift_mask_words_25d").format(mask=rm["prompt"])   # owner 12-04: Anima reads tags, so only positive words
        neg = f"{neg}, {setting.get(db, 'rift_mask_negative')}"      # owner 12-03: no eyeballs behind the mask
    keep = None                                                      # owner 12-02 (probe 6): mask words from the approved masked front
    if mask and src_asset_id is not None:                            # a masked angle starting from a picture
        src_v = AssetRepo(db).get(src_asset_id)                      # the start picture
        if src_v is not None and (src_v.variant or "").endswith(f"_lv{mask}_mask_era_front"):   # only from this level's own masked front (Lv.2-5 fronts start from Lv.1's: new mask words)
            keep = {"text": rm["prompt"], **setting.get(db, "rift_mask_keep")}   # replace the rift_masks words in both prompts
    sn = ((e.get("style_negative") or {}).get("en") or "").strip()   # owner 12-03: the era's "never draw" words (era.json style_negative)
    neg = f"{neg}, {sn}" if sn else neg                              # empty = the shared negative unchanged (honnoji)
    ap = ((e.get("anypose_prompt") or {}).get("en") or "").strip()  # owner 12-03: each era owns its AnyPose text (era.json); maids keep wf.pose_anypose
    if not ap and era_code != GLOBAL_ERA:                            # never fall back to a text shared by every era (global: wf.pose_anypose's card)
        raise AppError(400, "era.no_anypose", "這個時代沒有換姿勢文字（era.json anypose_prompt）")
    bw = (e.get("figure_base_workflow") or "").strip()              # owner 12-03: the era's own first-picture workflow; empty = the shared Anima graph
    base_wf = setting.get(db, f"wf.{bw}", None) if bw else None      # the workflow's DB copy (imported on the settings page)
    if bw and base_wf is None:                                       # named but not imported: never fall back to another model
        raise AppError(404, "wf.not_found", f"沒有這個 workflow：{bw}（請在設定頁匯入 workflows）")
    hc = setting.get(db, "figure_height_canvas")                     # {fill, ground}: shares of the canvas height (owner 11-30)
    u = e.get("universe") or {}
    every = [("figure", f) for f in u.get("figure") or []] + [(k, x) for k in ("maid", "rift") for x in (u.get(k) or {}).get("list") or []] \
        + [("maid", x) for x in (u.get("starter") or {}).get("list") or []]   # owner 12-01: starter maids count too
    tall = tall or max((h for h in (_who(e, k, x)[2] for k, x in every) if h), default=None)   # the era's tallest character fills the canvas
    todo, lacking = [], []                                           # ready characters, ids with missing data
    for fid in figure_ids:
        kind, f = _find(e, fid)                                      # None: not in this era
        g, look, cm = _who(e, kind, f, set(setting.get(db, "rift_mask_hidden_look")) if mask else None) if f else (None, "", None)
        if era_code == GLOBAL_ERA and f:                             # non-era maids: + her persona's expression (global_maids, owner 12-04)
            look = ", ".join(x for x in (look, ((f.get("persona") or {}).get("expression") or {}).get("en", "")) if x)
        outfit = wear["words"] if wear else outfit_text.strip() or (_outfit(e, kind, f, g, suit, as_maid) if f else "")   # a uniform: its own words
        style = ((e.get("style") or {}).get("en") or "").strip()     # owner 12-03: the era's dress rules (era.json style)
        outfit = f"{style}: {outfit}" if style and outfit else outfit   # every character of the era; empty style = unchanged
        if not f or g not in ("male", "female") or not look or not outfit or not cm:   # height is required (owner 11-30)
            lacking.append(fid); continue                            # never invent words
        todo.append((f, g, look, outfit, cm))
    src = None                                                       # his chosen picture: the other angles come from it
    if src_asset_id is not None:
        a = asset.get(db, src_asset_id)                              # 404 when missing
        if len(figure_ids) != 1 or a.figure_code != figure_ids[0]:   # one figure, his own picture only
            raise AppError(400, "figure.bad_src", "來源圖要是這位人物自己的圖，而且一次只能一位")
        src = {"path": a.path, "asset_id": str(a.id)}
    if lacking:                                                      # nothing queued when one lacks data
        raise AppError(400, "figure.missing_data", f"這些角色缺性別、外觀、身高或服裝：{', '.join(lacking)}")
    jobs = []
    if mask:
        tmpl = ps["pose"]["model"]                                   # e.g. base_{gender}_victory
        mid = "mask_{gender}_lv%d_%s" % (mask, tmpl.split("_{gender}_", 1)[1] if "_{gender}_" in tmpl else "idle")
        models = {x["id"]: x for x in _g("models3d.json")}
    for f, g, look, outfit, cm in todo:
        if mask:                                                     # this rift's gender
            e3 = models.get(mid.format(gender=g))
            if e3 is None:
                raise AppError(404, "mask.no_model", f"沒有 3D 面具模型 {mid.format(gender=g)}")
            m3d = {"model": e3["id"], "animation": e3["animation"]}  # worker renders this glb instead of the base body
        jobs.append(_push({"id": str(uuid7()), "kind": "figure", "era": era_code, "figure_id": f["id"], "gender": g,
                           "prompt": prompt.format(gender=g, look=look, outfit=outfit) + (f", {mw25}" if mw25 else ""), "negative": neg,
                           "anypose_prompt": ap.format(gender=g, look=look, outfit=outfit) + (f" {mw}" if mw else ""),   # same person words in every step
                           "model3d": m3d,                           # None: the set's base body; else the rift's mask glb
                           "mask_keep": keep,                        # owner 12-02 (probe 6): None as before; else describe image 1's mask
                           "outfit": wear or {"words": outfit, "photo": None, "worn": True},   # base picture wears it: no image 3; a uniform: its photo
                           "set": {**ps, "yaws": ys}, "lora": lora,  # angles of this request; where the maid LoRA goes
                           "hires": workflow.active(db, "maid_base").get("config"),   # same hi-res as a maid's first picture
                           "src": src,                               # None: start from text; else his chosen picture
                           "base_wf": base_wf,                       # owner 12-03: None = Anima (new_maid graph); else the era's own workflow
                           "variant_outfit": f"{prefix}uniform_{wear['code']}" if wear and not wear.get("battle") else f"{prefix}{'battle' if suit == 'battle_suit' else 'era'}",   # uniform_<code>_<angle> (owner 12-02)   # owner 12-01: [s{k}_[nomask_]]<outfit>_<pose>
                           "height": {"cm": cm, "tallest_cm": tall, **hc},   # owner 11-30: not all the same height
                           **({"maid_id": f["id"]} if era_code == GLOBAL_ERA else {}),   # non-era maids: also filed under her maid id
                           **_three_d(db), **(job_extra or {})}))    # AnyPose + head-kept 2.5D workflows; + headshot
    return {"queued": jobs}


def assets(db, era_code: str, ids: list[str]) -> dict:
    """Pictures of these era figures, grouped by figure id (owner 12-01: the era character page shows 35 at once)."""
    if EraRepo(db).by_code(Era, era_code) is None:                   # the era must exist
        raise AppError(404, "era.not_found", "沒有這個時代")
    if not 1 <= len(ids) <= 200:                                     # one page of characters
        raise AppError(400, "figure.bad_ids", "ids 要 1 到 200 個")
    out: dict = {i: [] for i in ids}                                 # every asked id, even without pictures
    for a in AssetRepo(db).of_figures(ids):                          # one query
        out[a.figure_code].append({"id": str(a.id), "variant": a.variant, "status": a.status,
                                   "url": f"/api/v1/admin/assets/{a.id}/file",   # admin file route: any status
                                   "width": a.width, "height": a.height, "created_at": a.created_at,
                                   "reviewed_at": a.reviewed_at})                       # owner 12-04: image_round report windows
    return {"figures": out}


ANGLE = {"front": 0, "l45": -45, "r45": 45}                          # slot angle word -> yaw
SUIT = {"era": "normal", "battle": "battle_suit"}                    # slot outfit word -> era.json traits key


def _slots(sets: list[dict]) -> dict:
    """Every slot name -> (outfit, pose set code, yaw), from pose_sets.json (owner 12-01 picture sets)."""
    out = {}
    for outfit in SUIT:
        for w, y in ANGLE.items():
            out[f"{outfit}_{w}"] = (outfit, "stand", y)              # era_front, battle_l45 ...
    for s in sets:
        if s.get("slot_names"):                                      # fight_b: battle_fight_l / _r
            for y, n in s["slot_names"].items():
                out[f"battle_{n}"] = ("battle", s["code"], int(y))
        elif s["code"] in ("won", "lost"):                           # battle_won_front ...
            for w, y in ANGLE.items():
                out[f"battle_{s['code']}_{w}"] = ("battle", s["code"], y)
    return out


def _table(db, era_code: str, char_id: str, set_k: int | None) -> tuple:
    """One character's slots: (kind, era.json entry, prefix, slot -> (outfit, pose, yaw), slot -> mask level, sets x).
    AppError when the era or the character is missing (moved from render_slots)."""
    kind, f = _find(_source(db, era_code)[0], char_id)               # an era's era.json, or global/maids.json
    if f is None:
        raise AppError(404, "character.not_found", "這個時代沒有這個角色")
    prefix, x = "", None                                             # figures: one set, no prefix
    if kind in ("maid", "rift"):                                     # owner 11-30: X sets per era maid / rift
        n = setting.get(db, "era_image_sets"); x = int(n.get(era_code, n["default"]))
        prefix = f"s{set_k}_" + ("nomask_" if kind == "rift" else "")   # e.g. s2_ / s3_nomask_
    base = _slots(_g("poses/pose_sets.json")["pose_sets"])
    table = {prefix + k: v for k, v in base.items()}                 # slot names of this character
    lvl = {}                                                         # slot -> mask level (rifts only)
    if kind == "rift":                                               # owner 12-01: + s{k}_lv{n}_mask_<slot>, n = 1..5
        for n in sorted({m["level"] for m in _g("rift_masks.json")["rift_masks"]}):
            for k2, v in base.items():
                sn = mask_variant(set_k, n, k2); table[sn] = v; lvl[sn] = n
    return kind, f, prefix, table, lvl, x


def mask_variant(set_k: int, level: int, slot: str) -> str:          # a rift's masked picture, e.g. s1_lv3_mask_era_front
    return f"s{set_k}_lv{level}_mask_{slot}"


def _uniform(prefix: str, slot: str) -> tuple[str, str] | None:
    """[s{k}_]uniform_<code>_<angle> -> (code, angle word); None for other slots (moved from render_slots)."""
    if not slot.startswith(f"{prefix}uniform_"):
        return None
    ucode, _, w = slot[len(prefix) + len("uniform_"):].rpartition("_")   # outfit code, front / l45 / r45
    return (ucode, w) if ucode and w in ANGLE else None


def _need(slot: str, spec: tuple, lvl: dict, prefix: str, set_k: int | None, ucode: str | None) -> str | None:
    """The approved slot this slot is drawn from; None = drawn from nothing (moved from render_slots)."""
    outfit, pose, yaw = spec
    if ucode:                                                        # uniform front: her era front; sides: her uniform front
        return f"{prefix}era_front" if yaw == 0 else f"{prefix}uniform_{ucode}_front"
    if slot in lvl:                                                  # owner 12-02 (probe 6): masked slots
        mf = mask_variant(set_k, lvl[slot], "era_front")                # this level's masked front
        m1 = mask_variant(set_k, 1, "era_front")                       # Lv.2-5 fronts from the approved Lv.1 masked front
        return (f"{prefix}{outfit}_front" if slot == m1 else m1) if slot == mf else mf   # Lv.1 front: from the no-mask front
    if not (pose == "stand" and yaw == 0):                           # every other angle: from the approved front
        return f"{prefix}{outfit}_front"
    return None


def render_slots(db, era_code: str, char_id: str, slots: list[str], set_k: int | None = None) -> dict:
    """Owner 12-01: the backend works out each slot (outfit, 3D pose, angle, source picture) from its name.
    Era maids and rifts: X sets (setting era_image_sets), slot names s{k}_..., rifts s{k}_nomask_... ."""
    kind, f, prefix, table, lvl, x = _table(db, era_code, char_id, set_k)
    if x is not None and (set_k is None or not 1 <= set_k <= x):    # era maids / rifts need a set 1..X
        return {"queued": [], "skipped": [{"slot": s, "code": "bad_set", "message": f"set 要是 1 到 {x}"} for s in slots]}
    as_maid = bool(f.get("maid")) if kind == "figure" else False     # figure maids: her maid version
    full = kind != "figure" or as_maid                               # men: era stand only
    want = [s for s in table if full or (table[s][0] == "era" and table[s][1] == "stand")] if slots == ["all"] else slots   # owner 12-02: rifts' "all" includes the Lv.1-5 mask slots
    pics = AssetRepo(db).of_figures([char_id])                       # every picture of this character, newest first
    approved = {a.variant: a for a in sorted(pics, key=lambda a: a.created_at)
                if a.status == "approved"}                           # newest approved per slot
    busy = outfit_render.queued_slots(char_id)                       # owner 12-03: slots already waiting or being drawn
    newest = {}                                                      # slot -> its newest picture (any status)
    for a in pics:
        newest.setdefault(a.variant, a)                              # first seen = newest
    groups, skipped = {}, []
    for slot in want:
        if slot in approved:                                         # owner 12-02: approved slots are never redrawn
            skipped.append({"slot": slot, "code": "approved", "message": "已核准，不重產"}); continue
        if slot in newest and newest[slot].status == "pending":      # owner 12-02: waiting for review, not redrawn
            skipped.append({"slot": slot, "code": "pending", "message": "還在等審核"}); continue
        if slot in busy:                                             # owner 12-03: already in the queue, no second job
            skipped.append({"slot": slot, "code": "queued", "message": "已在排隊"}); continue
        spec, wear = table.get(slot), None                           # never drawn, or newest is rejected: draw it
        if spec is None and kind != "rift" and slot.startswith(f"{prefix}uniform_"):   # owner 12-02: [s{k}_]uniform_<code>_<angle>
            u = _uniform(prefix, slot)                               # (outfit code, front / l45 / r45)
            o = MaidRepo(db).outfit(u[0]) if u else None             # the uniform (Outfits tab)
            if o is None or o.kind != "uniform" or not o.active:
                skipped.append({"slot": slot, "code": "no_uniform", "message": "沒有這套制服，或它沒有啟用"}); continue
            spec = ("uniform", "stand", ANGLE[u[1]])                 # stand pose, this angle
            wear = {"code": o.code, "words": o.description or "", "photo": o.reference_path, "worn": u[1] != "front",   # front: from her era picture + the uniform photo
                    "edit_prompt": setting.get(db, "outfit_render_prompt").format(outfit=o.description or "the outfit shown in image 2")}   # owner 12-04: dress her first (old outfit step words)
        if spec is None:                                             # unknown names
            skipped.append({"slot": slot, "code": "no_api", "message": "這一格還不能產"}); continue
        outfit, pose, yaw = spec
        if era_code == GLOBAL_ERA and outfit == "battle":            # owner 12-04: non-era maids' battle suit = her Outfits-tab battle suit
            bc = ((f.get("traits") or {}).get("battle_suit") or {}).get("outfit")
            o = MaidRepo(db).outfit(bc) if bc else None
            if o is None or o.kind != "battle_suit" or not o.active:
                skipped.append({"slot": slot, "code": "no_battle_suit", "message": "她沒有戰鬥服，或那套沒有啟用"}); continue
            front = slot == f"{prefix}battle_front"                  # front: from her era front + the suit photo (as a uniform front)
            wear = {"code": o.code, "words": o.description or "", "photo": o.reference_path, "worn": not front, "battle": True,
                    "edit_prompt": setting.get(db, "outfit_render_prompt_battle").format(outfit=o.description or "the outfit shown in image 2")}   # owner 12-04: dress her first, photo only as an idea
        src, need = None, (f"{prefix}era_front" if wear and wear.get("battle") and slot == f"{prefix}battle_front"
                           else _need(slot, spec, lvl, prefix, set_k, wear and not wear.get("battle") and wear["code"]))   # the approved slot this one starts from
        if need:
            front = approved.get(need)
            if front is None:
                skipped.append({"slot": slot, "code": "need_front", "message": f"需要先核准 {need}"}); continue
            src = front.id
        key = (outfit, pose, src, lvl.get(slot), wear and wear["code"], wear and wear["worn"])
        groups.setdefault(key, ([], [], wear))[0].append(yaw); groups[key][1].append(slot)
    queued, images = [], 0                                           # jobs, pictures they will draw (owner 12-03)
    for (outfit, pose, src, lv, _, _), (yaws, names, wear) in groups.items():
        pre = f"s{set_k}_lv{lv}_mask_" if lv else prefix             # the variant prefix of this group
        try:
            queued += render(db, era_code, [char_id], yaws, None, src, as_maid, SUIT.get(outfit, "normal"), pose, pre, lv, wear)["queued"]
            images += len(yaws)                                      # one picture per angle
        except AppError as x:                                        # e.g. a rift with no battle suit
            skipped += [{"slot": s, "code": "no_data", "message": x.message} for s in names]
    return {"queued": queued, "images": images, "skipped": skipped}


def era_of(figure_code: str) -> str | None:
    """The era whose era.json has this character (maid / rift / figure); "global" for a non-era maid; None when none."""
    if any(c["id"] == figure_code for c in _g("maids.json")["list"]):   # owner 12-04: non-era maids, same slots
        return GLOBAL_ERA
    for p in sorted(ERAS.glob("*/era.json")):                        # every era folder
        if _find(json.loads(p.read_text(encoding="utf-8")), figure_code)[0] is not None:
            return p.parent.name                                     # the folder = the era code
    return None


def name_of(era_code: str, figure_code: str) -> dict | None:
    """The character's 4-language name in that era."""
    e = ({"universe": {"maid": {"list": _g("maids.json")["list"]}}} if era_code == GLOBAL_ERA
         else json.loads((ERAS / era_code / "era.json").read_text(encoding="utf-8")))   # global/maids.json or the era.json
    return (_find(e, figure_code)[1] or {}).get("name")


MASK_FRONT = re.compile(r"^s(\d+)_lv(\d+)_mask_era_front$")          # s1_lv1_mask_era_front -> set 1, Lv.1


def mask_followups(db, a) -> dict | None:
    """Owner 12-03: approved Lv.N masked era front -> every other Lv.N slot (both suits); Lv.1 -> also Lv.2-5 era fronts."""
    m = MASK_FRONT.match(a.variant or "")                            # only masked era fronts
    if not m or not a.figure_code:
        return None
    k, n = int(m[1]), int(m[2])                                      # set, level
    era_code = era_of(a.figure_code)                                 # the era this rift lives in
    if era_code is None or _find(json.loads((ERAS / era_code / "era.json").read_text(encoding="utf-8")), a.figure_code)[0] != "rift":
        return None
    base = _slots(_g("poses/pose_sets.json")["pose_sets"])           # era_front, battle_l45, battle_fight_l ...
    slots = [f"s{k}_lv{n}_mask_{b}" for b in base if f"s{k}_lv{n}_mask_{b}" != a.variant]   # rest of this level
    if n == 1:                                                       # Lv.2-5 fronts start from the Lv.1 front
        slots += [f"s{k}_lv{x['level']}_mask_era_front" for x in _g("rift_masks.json")["rift_masks"] if x["level"] != 1]
    return render_slots(db, era_code, a.figure_code, slots, k)       # skips approved / pending / need_front


def descendants(db, era_code: str, char_id: str, variant: str, direct: bool = False) -> list[str]:
    """Owner 12-03 (A): every slot drawn from this slot's picture, and from those (direct=True: one step only).
    e.g. s1_lv1_mask_era_front -> other Lv.1 slots, Lv.2-5 fronts, their slots."""
    m = re.match(r"s(\d+)_", variant)                                # s{k}_... : era maids / rifts
    k = int(m[1]) if m else None
    kind, _, prefix, table, lvl, _ = _table(db, era_code, char_id, k)
    have = {a.variant for a in AssetRepo(db).of_figures([char_id]) if a.variant}   # + uniform slots she has pictures in
    parent = {}                                                      # slot -> the slot it is drawn from
    for s in set(table) | have:
        spec, u = table.get(s), (_uniform(prefix, s) if kind != "rift" else None)
        if spec is None and u:
            spec = ("uniform", "stand", ANGLE[u[1]])                 # uniforms stand, at this angle
        if spec is not None and (p := _need(s, spec, lvl, prefix, k, u and u[0])):
            parent[s] = p
    out, todo = [], [variant]                                        # walk down the tree
    while todo:
        x = todo.pop()
        for s, p in parent.items():
            if p == x and s not in out:
                out.append(s)
                if not direct:
                    todo.append(s)                                   # and what is drawn from it
    return out


def cascade_plan(db, era_code: str, char_id: str, variant: str) -> dict:
    """What cascade() would remove: slots, picture ids, and how many are approved (the confirm box). Changes nothing."""
    slots = descendants(db, era_code, char_id, variant)
    rows = [a for a in AssetRepo(db).of_figures([char_id]) if a.variant in slots]   # every status
    return {"slots": slots, "ids": [a.id for a in rows], "removed": len(rows), "approved": sum(a.status == "approved" for a in rows)}


def cascade(db, era_code: str, char_id: str, variant: str) -> dict:
    """Owner 12-03 (A): remove every picture drawn from this slot's picture, approved too (DB rows, files on ai-02, S3).
    The removed slots are drawn again when the new source is approved (image_check.after_approve)."""
    plan = cascade_plan(db, era_code, char_id, variant)
    rows = [a for a in AssetRepo(db).of_figures([char_id]) if a.id in plan["ids"]]
    files = [(a.path, a.s3_key, list(a.sizes or [])) for a in rows] # kept before the rows go
    AssetRepo(db).purge_commit(rows)                                 # same path as drop_assets (approved too)
    for p, k, z in files:                                            # only after the DB said yes
        asset.drop_files(p, k, z)
    return plan


def drop_assets(db, era_code: str, char_id: str, before: int, include_approved: bool) -> dict:
    """Owner 12-01: delete an era character's pictures made before `before` (epoch ms): DB rows, files on ai-02, S3.
    Approved ones only when include_approved (purge, as the maid delete API)."""
    if EraRepo(db).by_code(Era, era_code) is None:                   # the era must exist
        raise AppError(404, "era.not_found", "沒有這個時代")
    rows = [a for a in AssetRepo(db).of_figures([char_id])
            if a.created_at < before and (include_approved or a.status != "approved")]   # older than the fix
    files = [(a.path, a.s3_key, list(a.sizes or [])) for a in rows]                       # kept before the rows go
    AssetRepo(db).purge_commit(rows)                                 # rows first (approved too when asked)
    n = {"files": 0, "s3": 0}
    for p, k, z in files:                                               # only after the DB said yes
        for x, v in asset.drop_files(p, k, z).items():
            n[x] += v
    return {"deleted": len(rows), **n}


def recent(db, era_code: str, limit: int) -> dict:
    """Owner 12-01: the admin page of the latest era character pictures: jobs (queued / running / failed) and the
    newest pictures (pending / approved / rejected), with each character's name."""
    from controller import outfit_render                             # the queue
    path = ERAS / era_code / "era.json"
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    if not 1 <= limit <= 500:
        raise AppError(400, "figure.bad_limit", "limit 要 1 到 500")
    e = json.loads(path.read_text(encoding="utf-8")); u = e.get("universe") or {}
    who = {f["id"]: ("figure", f) for f in u.get("figure") or []}
    for k in ("maid", "rift", "starter"):
        who |= {x["id"]: (k, x) for x in (u.get(k) or {}).get("list") or []}
    name = lambda i: (who.get(i, (None, {}))[1].get("name") or {})   # {en, ja, zh_tw, zh_cn}
    kind = lambda i: who.get(i, (None, {}))[0]                       # figure / maid / rift / starter
    jobs = [j | {"name": name(j["figure_id"]), "kind": kind(j["figure_id"])} for j in outfit_render.figure_jobs(era_code)["jobs"]]
    pics = [{"id": str(a.id), "figure_id": a.figure_code, "name": name(a.figure_code), "kind": kind(a.figure_code),
             "variant": a.variant, "status": a.status, "url": f"/api/v1/admin/assets/{a.id}/file",
             "width": a.width, "height": a.height, "created_at": a.created_at}
            for a in AssetRepo(db).recent_figures(list(who), limit)]
    return {"jobs": jobs, "pictures": pics}


def redraw(db, era_code: str, asset_id) -> dict:
    """Owner 12-01 (renders page): draw this picture's slot again, then delete the old one (DB, ai-02, S3).
    Nothing is deleted when the slot cannot be drawn now (e.g. need_front)."""
    import re
    a = asset.get(db, asset_id)                                      # 404 when missing
    if not a.figure_code or not a.variant:
        raise AppError(400, "figure.not_character", "這張不是時代角色的圖")
    if a.status == "approved":                                       # approved pictures are kept (checked before drawing)
        raise AppError(409, "asset.immutable", "已核准的圖不能重畫")
    m = re.match(r"s(\d+)_", a.variant)                              # s{k}_... : era maids / rifts / starters
    out = render_slots(db, era_code, a.figure_code, [a.variant], int(m.group(1)) if m else None)
    if out["queued"]:                                                # only when the new one is on its way
        asset.delete(db, a.id)                                       # 409 for approved pictures (kept)
    return {**out, "deleted": bool(out["queued"])}
