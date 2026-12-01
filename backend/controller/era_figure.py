"""Pictures of an era's figures (owner 11-30): one job per figure, drawn by worker/render.py run_figure through the
3D base body (AnyPose + head-kept 2.5D). Words come only from era.json and the settings; missing data = 400."""
from __future__ import annotations                                   # type hints as text

import json                                                          # era.json

from uuid_utils.compat import uuid7                                  # job ids

from controller import asset, setting, workflow                      # his source picture, prompt templates, active workflows
from controller.outfit_render import ERAS, _g, _push, _three_d       # era.json folder, global files, the queue, 3D workflows
from helper.errors import AppError                                   # {"code","message"} errors
from model.asset import AssetRepo                                    # figure pictures (reads through AssetRepo)
from model.era import Era, EraRepo                                   # the era must exist (reads through EraRepo)

LORA = ("head_only", "none")                                         # where the maid LoRA (mymaid25d) is used


def _look(look: dict) -> str:                                        # "field: en" for every filled field (owner 11-30)
    out = []                                                         # the parts
    for k, v in look.items():                                        # age, height, figure, face ...
        en = (v.get("en") or "").strip() if isinstance(v, dict) else ""   # the English word(s)
        if en and en.lower() != "none":                              # empty or "none": skipped
            out.append(f"{k.replace('_', ' ')}: {en}")               # e.g. "eye shape: long narrow phoenix eyes"
    return ", ".join(out)                                            # one line for {look}


def render(db, era_code: str, figure_ids: list[str], yaws: list[int] | None, lora: str | None,
           src_asset_id=None, as_maid: bool = False, suit: str = "normal", pose: str = "stand") -> dict:   # as_maid: her maid version; suit: normal / battle_suit; pose: a pose set code (owner 12-01)
    path = ERAS / era_code / "era.json"                              # the template, as era_maids reads it
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    e = json.loads(path.read_text(encoding="utf-8"))                 # the era
    by_id = {f["id"]: f for f in (e.get("universe") or {}).get("figure") or []}   # this era's figures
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
    ap = setting.get(db, "figure_anypose_prompt")                    # AnyPose text for figures (owner 11-30); maids keep wf.pose_anypose
    hc = setting.get(db, "figure_height_canvas")                     # {fill, ground}: shares of the canvas height (owner 11-30)
    def cm(f: dict) -> float | None:                                 # his height in cm from his look (traits.look.<gender>.height.en)
        v = (((f.get("traits") or {}).get("look") or {}).get(f.get("gender") or "", {}).get("height") or {})
        try:
            return float(str(v.get("en") if isinstance(v, dict) else v).strip())
        except ValueError:                                           # empty or not a number
            return None
    tall = max((h for h in (cm(f) for f in by_id.values()) if h), default=None)   # the era's tallest figure fills the canvas
    todo, lacking = [], []                                           # ready figures, ids with missing data
    for fid in figure_ids:
        f = by_id.get(fid)                                           # None: not in this era
        g = (f or {}).get("gender")                                  # male / female
        t = (f or {}).get("traits") or {}
        look = _look((t.get("look") or {}).get(g or "", {}))         # his look words
        n = ((((f or {}).get("maid") or {}).get("traits") or {}).get(suit) or {}) if as_maid else (t.get(suit) or {})   # figure maid: figure.maid.traits.<suit>
        if n.get("suit"):                                            # a suit of the era's maid pool (universe.maid.traits_pool.<gender>.<suit>)
            pool = (((e.get("universe") or {}).get("maid") or {}).get("traits_pool") or {}).get(g or "", {}).get(suit) or []
            n = next((x for x in pool if x.get("id") == n.get("id")), {})   # {suit, id, inner}; {} when the id is unknown
        inner = n.get("inner") or ""                                 # text, or {en, ja, zh_tw, zh_cn}
        outfit = (inner.get("en") if isinstance(inner, dict) else inner or "").strip()   # English words only
        if not f or g not in ("male", "female") or not look or not outfit or not cm(f):   # height is required (owner 11-30)
            lacking.append(fid); continue                            # never invent words
        todo.append((f, g, look, outfit))
    src = None                                                       # his chosen picture: the other angles come from it
    if src_asset_id is not None:
        a = asset.get(db, src_asset_id)                              # 404 when missing
        if len(figure_ids) != 1 or a.figure_code != figure_ids[0]:   # one figure, his own picture only
            raise AppError(400, "figure.bad_src", "來源圖要是這位人物自己的圖，而且一次只能一位")
        src = {"path": a.path, "asset_id": str(a.id)}
    if lacking:                                                      # nothing queued when one lacks data
        raise AppError(400, "figure.missing_data", f"這些人物缺性別、英文外觀或服裝：{', '.join(lacking)}")
    jobs = []
    for f, g, look, outfit in todo:
        jobs.append(_push({"id": str(uuid7()), "kind": "figure", "era": era_code, "figure_id": f["id"], "gender": g,
                           "prompt": prompt.format(gender=g, look=look, outfit=outfit), "negative": neg,
                           "anypose_prompt": ap.format(gender=g, look=look, outfit=outfit),   # same person words in every step
                           "outfit": {"words": outfit, "photo": None, "worn": True},   # base picture wears it: no image 3
                           "set": {**ps, "yaws": ys}, "lora": lora,  # angles of this request; where the maid LoRA goes
                           "hires": workflow.active(db, "maid_base").get("config"),   # same hi-res as a maid's first picture
                           "src": src,                               # None: start from text; else his chosen picture
                           "variant_outfit": "battle" if suit == "battle_suit" else "era",   # owner 12-01: variant = <outfit>_<pose>, e.g. battle_won_l45
                           "height": {"cm": cm(f), "tallest_cm": tall, **hc},   # owner 11-30: not all the same height
                           **_three_d(db)}))                         # AnyPose + head-kept 2.5D workflows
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
                                   "width": a.width, "height": a.height, "created_at": a.created_at})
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


def render_slots(db, era_code: str, char_id: str, slots: list[str]) -> dict:
    """Owner 12-01: the backend works out each slot (outfit, 3D pose, angle, source picture) from its name."""
    path = ERAS / era_code / "era.json"
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    e = json.loads(path.read_text(encoding="utf-8"))
    f = next((x for x in (e.get("universe") or {}).get("figure") or [] if x["id"] == char_id), None)
    if f is None:                                                    # era maids / rifts: not wired yet (owner 12-01, next step)
        return {"queued": [], "skipped": [{"slot": s, "code": "no_api", "message": "這類角色還不能產圖"} for s in slots]}
    as_maid = bool(f.get("maid"))                                    # figure maids: her maid version
    table = _slots(_g("poses/pose_sets.json")["pose_sets"])
    want = [s for s in table if as_maid or (s.startswith("era_") and table[s][1] == "stand")] if slots == ["all"] else slots
    approved = {a.variant: a for a in sorted(AssetRepo(db).of_figures([char_id]), key=lambda a: a.created_at)
                if a.status == "approved"}                           # newest approved per slot
    groups, skipped = {}, []
    for slot in want:
        spec = table.get(slot)
        if spec is None:                                             # uniform_* and unknown names
            skipped.append({"slot": slot, "code": "no_api", "message": "這一格還不能產（uniform 和 Rift 尚未支援）"}); continue
        outfit, pose, yaw = spec
        src = None
        if not (pose == "stand" and yaw == 0):                       # everything but the front starts from the approved front
            front = approved.get(f"{outfit}_front")
            if front is None:
                skipped.append({"slot": slot, "code": "need_front", "message": f"需要先核准 {outfit}_front"}); continue
            src = front.id
        groups.setdefault((outfit, pose, src), []).append(yaw)
    queued = []
    for (outfit, pose, src), yaws in groups.items():
        queued += render(db, era_code, [char_id], yaws, None, src, as_maid, SUIT[outfit], pose)["queued"]
    return {"queued": queued, "skipped": skipped}
