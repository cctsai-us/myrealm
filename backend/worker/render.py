"""Render worker (owner 2026-11-24): pops jobs that controller/outfit_render.py queued in Redis and runs each through
gpu_mgmt: "outfit" = Qwen-Image-Edit on her approved picture (templates/render/outfit_edit.json; kind comfyui_edit pinned to ai-02/0,
the card that keeps the edit model loaded — 0050tech 2026-11-26),
"new_maid" = Anima + our LoRA txt2img (templates/render/new_maid.json). Every outfit edit then gets the 2.5D pass
(templates/render/style_25d.json: Anima + LoRA img2img, denoise 0.55, RMBG; owner rule). Saves the picture under
ASSET_ROOT/maids/<maid_id>/ and registers it as a pending asset through the admin API. One job at a time.
Run: python ../script/env_run.py ../envs/.env.dev python -m worker.render  [--once]"""
import base64                                                        # input pictures travel with the job
import copy                                                          # one fresh graph per job
import io                                                            # a landmark photo in memory
import json                                                          # queue entries, templates
import logging                                                       # journal output
import os                                                            # settings from env
import random                                                        # seed per job
import sys                                                           # --once
import time                                                          # created_at of the record
from pathlib import Path                                             # files

from PIL import Image                                                # the real picture size

import httpx                                                         # admin API

from controller import asset                                         # ASSET_ROOT
from controller.outfit_render import CURRENT, FAILED, META, QUEUE, slot_name   # the Redis keys (named in one place), slot names
from uuid_utils.compat import uuid7                                  # fresh job id when a job is put back (owner 12-03)
from core.redis import get_redis                                     # the queue
from helper import body3d, team_compose                              # base body renders (3D); team pictures: paste by the layout
from provider import gpu_mgmt                                        # the only way to the GPUs

log = logging.getLogger("render")                                    # logger
TEMPLATES = Path(__file__).resolve().parents[1] / "data" / "templates" / "render"   # outfit_edit.json, new_maid.json
API = os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/")   # this project's API
WAIT_S = float(os.getenv("RENDER_WAIT_S", "1800"))                   # a job may queue behind other projects
MODEL = {"outfit": "qwen_image_edit_2511_lightning", "new_maid": "anima_merge+mymaid25d_anima_c_e3@0.5"}   # recorded per asset
STYLE = {"outfit": "outfit_edit", "new_maid": "mymaid25d"}           # recorded per asset (as the first 4 maids)
TEMPLATE = {"outfit": "outfit_edit", "new_maid": "new_maid"}         # graph template per kind (in the record)


def template(name: str) -> dict:                                     # a graph template without its notes
    g = copy.deepcopy(json.loads((TEMPLATES / f"{name}.json").read_text(encoding="utf-8"))["graph"])   # fresh copy
    for node in g.values():                                          # every node
        node.pop("_note", None)                                      # notes are not for ComfyUI
    return g                                                         # ready to fill


def outfit_graph(job: dict, src_name: str, ref_name: str | None) -> dict:   # Qwen-Image-Edit, one maid's new outfit
    g = template("outfit_edit")                                      # the edit graph
    g["21"]["inputs"]["image"] = src_name                            # image 1: the maid
    g["5"]["inputs"]["prompt"] = job["prompt"]                       # the instruction
    if ref_name:                                                     # a uniform photo was given
        g["22"]["inputs"]["image"] = ref_name                        # image 2
    else:                                                            # text only
        del g["22"]                                                  # no image 2 node
        for n in ("5", "6"):                                         # both encoders
            g[n]["inputs"].pop("image2")                             # without image 2
    return g                                                         # ready


def style_graph(job: dict, edit_name: str, seed: int, st: dict) -> dict:   # 2.5D pass on a Qwen-Image-Edit result
    g = template("new_maid")                                         # Anima + mymaid25d LoRA (same as new maids)
    g["5"]["inputs"]["text"] = job["pass_prompt"]                    # trigger word + her looks + the new outfit
    g["6"]["inputs"]["text"] = f"{job['pass_negative']}, {st['negative_extra']}"   # + flat color etc.
    del g["7"]                                                       # no empty latent: start from the edit
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": edit_name}}   # the edit result
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}   # into latent
    g["8"]["inputs"].update(latent_image=["21", 0], denoise=st["denoise"], seed=seed)   # img2img (0.55 proven)
    g["30"] = {"class_type": st["rmbg"]["class_type"], "inputs": {**st["rmbg"]["inputs"], "image": ["9", 0]}}   # cut out
    g["10"]["inputs"]["images"] = ["30", 0]                          # save the cut-out (RGBA)
    return g                                                         # ready


def _hires(g: dict, cfg: dict | None, sampler: str = "8") -> dict | None:   # owner 11-29: second pass at a bigger size
    if not cfg or not cfg.get("hires_scale"):                        # not configured: one pass as before
        return None
    g["50"] = {"class_type": "LatentUpscaleBy", "inputs": {"samples": [sampler, 0],
               "upscale_method": cfg["hires_upscale_method"], "scale_by": cfg["hires_scale"]}}   # bigger latent
    g["51"] = {"class_type": "KSampler", "inputs": {**{k: v for k, v in g[sampler]["inputs"].items() if k not in ("latent_image", "denoise")},
               "latent_image": ["50", 0], "denoise": cfg["hires_denoise"]}}   # same model, seed, steps; low strength
    g["9"]["inputs"]["samples"] = ["51", 0]                          # decode the second pass
    return {"step": "hires", "scale": cfg["hires_scale"], "denoise": cfg["hires_denoise"],
            "method": cfg["hires_upscale_method"]}                   # recorded in the picture's .json


def _png_b64(im) -> str:                                             # PIL picture -> base64 PNG for gpu_mgmt
    import io                                                        # bytes in memory
    b = io.BytesIO(); im.convert("RGB").save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()


def pose_3d(pic: bytes, body: dict, wf: dict, seed: int, tag: str, extra: str = "", outfit: dict | None = None,
            prompt: str | None = None, card: str | None = None) -> tuple[bytes, dict]:   # prompt: whole text (figures); card: replaces the model-card text (pose set anypose_prompt, owner 11-30)
    """AnyPose (owner 11-29, every pic must use 3d): image 1 = her picture on a white card, image 2 = the base body render;
    she takes the body's pose and angle. Graph = outfit_edit.json + AnyPose unet + its model-card words + 2511 reference method."""
    import io                                                        # picture bytes
    gr = wf["graph"]                                                 # unet, prompt, edit_scale
    g = template("outfit_edit")                                      # the 2511 edit graph
    g["1"]["inputs"]["unet_name"] = gr["unet"]                       # AnyPose merged model
    g["21"]["inputs"]["image"], g["22"]["inputs"]["image"] = "ap_person.png", "ap_pose.png"
    photo = outfit.get("photo") if outfit and not outfit.get("worn") else None   # image 3 only when image 1 does not wear it yet
    words = (outfit or {}).get("words") or ""                        # owner 11-29: her outfit in every step
    ow = (wf["config"]["outfit_words"] if photo else wf["config"]["outfit_words_worn"]).format(words=words) if words else ""
    g["5"]["inputs"]["prompt"] = prompt or f"{card or gr['prompt']} {extra} {ow}".strip()   # figures: their own text; maids: model card words (+ extra, e.g. no bag) + the outfit
    g["8"]["inputs"]["seed"] = seed
    for k, src in (("31", "5"), ("32", "6")):                        # 2511 reference method
        g[k] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": [src, 0], "reference_latents_method": "index_timestep_zero"}}
    g["8"]["inputs"]["positive"], g["8"]["inputs"]["negative"] = ["31", 0], ["32", 0]
    g["10"]["inputs"]["filename_prefix"] = f"{tag}_pose3d"
    im = Image.open(io.BytesIO(pic)).convert("RGBA")                 # her picture
    card = Image.new("RGBA", im.size, wf["config"]["card_color"])   # owner 11-29: grey card; white made AnyPose paint a checkerboard
    sc = gr["edit_scale"]; sm = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
    card.alpha_composite(sm, ((im.width - sm.width) // 2, im.height - sm.height - (im.height - sm.height) // 5))
    bp = Image.open(body["render"]["file"]).convert("RGBA")          # the base body render
    bw = Image.new("RGBA", bp.size, wf["config"]["card_color"])      # same card colour
    mg = float(wf["config"].get("pose_margin", 0))                   # owner 12-01: room around the body (feet were cut at the edge)
    if mg > 0:
        bp = bp.resize((int(bp.width * (1 - 2 * mg)), int(bp.height * (1 - 2 * mg))), Image.LANCZOS)
    bw.alpha_composite(bp, ((bw.width - bp.width) // 2, (bw.height - bp.height) // 2))   # centred on the card
    images = {"ap_person.png": _png_b64(card), "ap_pose.png": _png_b64(bw)}
    if photo:                                                        # image 3 = the outfit (same card colour)
        op = Image.open(photo).convert("RGBA"); oc = Image.new("RGBA", op.size, wf["config"]["card_color"]); oc.alpha_composite(op)
        g["23"] = {"class_type": "LoadImage", "inputs": {"image": "ap_outfit.png"}}
        g["5"]["inputs"]["image3"] = g["6"]["inputs"]["image3"] = ["23", 0]
        images["ap_outfit.png"] = _png_b64(oc)
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": images}, WAIT_S, gpu_id=wf["gpu_id"])   # AnyPose card
    return gpu_mgmt.fetch(_first(o)), {"step": "pose_3d", "gpu_job_id": o.get("job_id"), "seed": seed, "unet": gr["unet"],
                                       "body3d": body["id"], "workflow": g}


def trim_rim(posed: bytes, fin: bytes, pw: dict, tag: str) -> tuple[bytes, dict]:
    """Owner 11-29 (white rims, dirty hair gaps): cut the AnyPose picture out once (her outline before the 2.5D and
    hi-res passes), grow it by mask_grow_px and keep only the part of the final cut-out inside it."""
    import io                                                        # picture bytes
    from PIL import ImageChops, ImageFilter                          # min of two masks, grow
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # RMBG settings
    n = f"{tag}_outline.png"
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": n}},
         "2": {"class_type": st["rmbg"]["class_type"], "inputs": {**st["rmbg"]["inputs"], "image": ["1", 0]}},
         "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": f"{tag}_outline"}}}
    o = gpu_mgmt.run(st["kind"], {"workflow": g, "images": {n: base64.b64encode(posed).decode()}}, WAIT_S, gpu_id=None)
    im = Image.open(io.BytesIO(fin)).convert("RGBA")                 # the final cut-out
    m = Image.open(io.BytesIO(gpu_mgmt.fetch(_first(o)))).getchannel("A").resize(im.size, Image.LANCZOS)   # her AnyPose outline
    px = int(pw["config"]["mask_grow_px"])
    if px > 0:
        m = m.filter(ImageFilter.MaxFilter(2 * px + 1))              # a little bigger: keeps hair tips
    a = im.getchannel("A")                                           # the final picture's own cut-out
    kept = ImageChops.darker(a, m)                                   # inside both outlines (cleans white rims)
    out_side = ImageChops.subtract(a, m)                             # what the outline would cut away
    r = int(pw["config"]["keep_blob_px"])                            # owner 12-01: parts thicker than 2r survive
    blobs = out_side.filter(ImageFilter.MinFilter(2 * r + 1)).filter(ImageFilter.MaxFilter(2 * r + 1))   # opening: thin rims vanish, moved hands / hair caps stay
    im.putalpha(ImageChops.lighter(kept, ImageChops.darker(a, blobs)))   # the clean cut + the thick parts it wrongly cut
    out = io.BytesIO(); im.save(out, "PNG")
    return out.getvalue(), {"step": "trim_rim", "gpu_job_id": o.get("job_id"), "mask_grow_px": px}


def head_keep_pass(pic: bytes, words: str, neg: str, wf: dict, seed: int, size: tuple, tag: str, outfit: dict | None = None,
                   lora: bool = True) -> tuple[bytes, list]:   # lora False: no maid LoRA (figure test B, owner 11-30)
    """2.5D with the head kept (FaceSegment), then hi-res over the whole picture, then RMBG (owner 11-29)."""
    cfg = wf["config"]
    hk = json.loads((TEMPLATES / "pose_edit_probe.json").read_text(encoding="utf-8"))["head_keep"]   # FaceSegment: all but the head
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # RMBG
    g = template("new_maid")                                         # Anima + mymaid25d LoRA
    if not lora:                                                     # figure test B: no maid LoRA in the 2.5D step
        _no_lora(g)                                                  # before _hires: the hi-res pass copies node 8's model
    ow = (outfit or {}).get("words") or ""                           # owner 11-29: her outfit in every step
    if ow and ow not in words:
        words = words.replace(cfg["outfit_placeholder"], ow) if cfg["outfit_placeholder"] in words else f"{words}, {ow}"
    g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = words, neg
    del g["7"]                                                       # start from the picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"{tag}_posed.png"}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["40"] = {"class_type": hk["class_type"], "inputs": {**hk["inputs"], "images": ["20", 0]}}
    mask = ["40", 1]                                                 # repaint everything but the head
    hair = cfg.get("hair_keep")                                      # owner 12-01: long hair outside the face mask was redrawn into streaks
    if hair:                                                         # full-body parser (e.g. ClothesSegment Hair/Hat/Face): keep those too
        g["42"] = {"class_type": hair["class_type"], "inputs": {**hair["inputs"], "images": ["20", 0]}}
        g["43"] = {"class_type": "MaskComposite", "inputs": {"destination": ["40", 1], "source": ["42", 1],
                                                             "x": 0, "y": 0, "operation": "subtract"}}   # repaint area minus hair
        mask = ["43", 0]
    g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": mask}}
    g["8"]["inputs"].update(latent_image=["41", 0], denoise=cfg["denoise"], seed=seed)
    hs = _hires(g, cfg)                                              # bigger second pass
    if hs:                                                           # repaint the whole bigger picture (not only the body)
        g["52"] = {"class_type": "SolidMask", "inputs": {"value": 1.0, "width": int(size[0] * cfg["hires_scale"]), "height": int(size[1] * cfg["hires_scale"])}}
        g["53"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["50", 0], "mask": ["52", 0]}}
        g["51"]["inputs"]["latent_image"] = ["53", 0]
    g["30"] = {"class_type": st["rmbg"]["class_type"], "inputs": {**st["rmbg"]["inputs"], "image": ["9", 0]}}   # cut out
    g["10"]["inputs"].update(images=["30", 0], filename_prefix=f"{tag}_head25d")
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": {f"{tag}_posed.png": base64.b64encode(pic).decode()}},
                     WAIT_S, gpu_id=wf["gpu_id"])                    # Anima card
    steps = [{"step": "pass_25d_head", "gpu_job_id": o.get("job_id"), "seed": seed, "denoise": cfg["denoise"], "workflow": g}]
    return gpu_mgmt.fetch(_first(o)), steps + ([hs] if hs else [])


def _no_lora(g: dict) -> dict:                                       # owner 11-30 test B: Anima without the maid LoRA
    g.pop("4", None)                                                 # LoraLoaderModelOnly (mymaid25d)
    g["8"]["inputs"]["model"] = ["1", 0]                             # the sampler takes the plain model
    return g


def new_maid_graph(job: dict) -> dict:                               # Anima + LoRA, a new maid's first picture
    g = template("new_maid")                                         # the txt2img graph
    g["5"]["inputs"]["text"] = job["prompt"]                         # trigger word + her looks + uniform
    g["6"]["inputs"]["text"] = job["negative"]                       # negative
    return g                                                         # ready


def light_graph(job: dict, name: str, seed: int) -> dict:            # one light 2.5D pass over a whole team picture
    hk = json.loads((TEMPLATES / "pose_edit_probe.json").read_text(encoding="utf-8"))["head_keep"]   # FaceSegment: all but heads
    g = template("new_maid")                                         # Anima + mymaid25d LoRA
    g["5"]["inputs"]["text"] = job["trigger"]                        # the LoRA trigger word only
    g["6"]["inputs"]["text"] = job["pass_negative"]                  # the usual negative
    del g["7"]                                                       # no empty latent: start from the picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": name}}   # the pasted team picture
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}   # into latent
    g["40"] = {"class_type": hk["class_type"], "inputs": {**hk["inputs"], "images": ["20", 0]}}   # every face kept
    lay = job["layout"]
    if lay.get("seam_px"):                                           # owner 11-29: repaint only the joins, never the approved pictures
        g["40"]["inputs"]["Hair"] = False                            # faces only kept (hair edges carry the white rim)
        g["42"] = {"class_type": "LoadImage", "inputs": {"image": seam_name(name)}}   # white = outline bands (team_compose.seams)
        g["43"] = {"class_type": "ImageToMask", "inputs": {"image": ["42", 0], "channel": "red"}}
        g["44"] = {"class_type": "MaskComposite", "inputs": {"destination": ["43", 0], "source": ["40", 1], "x": 0, "y": 0,
                                                             "operation": "multiply"}}   # bands minus faces
        g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["44", 0]}}
        denoise = lay["seam_denoise"]                                # strength from the layout
    else:                                                            # old layouts: all but faces
        g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 1]}}   # repaint all but faces
        denoise = lay["denoise"]
    g["8"]["inputs"].update(latent_image=["41", 0], denoise=denoise, seed=seed)
    g["10"]["inputs"]["filename_prefix"] = f"team_{job['id']}"       # traceable in ComfyUI's output
    return g                                                         # ready


def seam_name(name: str) -> str:                                     # the seam mask sent with a team picture
    return name.replace(".png", "_seam.png")


def _first(out: dict) -> str:                                        # the one picture of a gpu_mgmt result
    f = (out.get("files") or [{}])[0]                                # first file
    if not f.get("url"):                                             # nothing came back
        raise RuntimeError("no image in the result")
    return f["url"]                                                  # where to fetch it


def run_team(job: dict) -> None:                                     # kind "team" (owner 11-29): maids -> one picture
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # the 2.5D recipe (card, denoise, cut-out)
    seed, pics, steps = random.randint(1, 2**31 - 1), [], []         # one seed per job
    bodies = []                                                      # body3d records, one per slot
    for i, s in enumerate(job["slots"]):                             # each maid, slot order
        src = Path(s["src"]).read_bytes()                            # her approved picture (cut out)
        if job.get("compose_only"):                                  # owner 11-29: only approved pictures, never generate here
            pics.append(src)
            steps.append({"slot": i, "asset_id": s.get("asset_id"), "variant": s.get("variant")})
            continue
        yaw = job["layout"]["slots"][i].get("body_yaw", 0)           # this slot's angle
        if job.get("pose_3d") and yaw == 0 and job["layout"].get("reuse_if_yaw_0"):   # owner 11-29: front slot = her approved picture as is
            pics.append(src)
            steps.append({"slot": i, "reused": s["src"], "body_yaw": 0})
            continue
        if job.get("pose_3d"):                                       # owner 11-29: every pic through the 3D base body
            pw, hw = job["pose_3d"], job["pass_25d_head"]; c = {**pw["config"], **job["layout"].get("pose", {})}   # the layout's own pose (team: standing)
            body = body3d.render(c["model"].format(gender=s.get("gender", "female")), c["animation"], c["frame"],
                                 job["layout"]["slots"][i].get("body_yaw", c["body_yaw"]), c["width"], c["height"])   # the slot's angle
            rm = job["layout"].get("remove") or {}                     # owner 11-29: no bag or purse in the team shot
            posed, s1 = pose_3d(src, body, pw, seed + i, f"team_{job['id']}_{i}", rm.get("pose_words", ""), s.get("outfit"))
            neg = ", ".join(x for x in (job["pass_negative"], st["negative_extra"], rm.get("negative")) if x)
            fin, s2 = head_keep_pass(posed, s["pass_prompt"], neg, hw,
                                     seed + i + 100, (c["width"], c["height"]), f"team_{job['id']}_{i}", s.get("outfit"))
            fin, s3 = trim_rim(posed, fin, pw, f"team_{job['id']}_{i}"); s2.append(s3)   # no white rim (owner 11-29)
            pics.append(fin); bodies.append(body)
            steps.append({"slot": i, "pose_3d_gpu_job_id": s1["gpu_job_id"], "pass_25d_head_gpu_job_id": s2[0]["gpu_job_id"], "body_yaw": body["body_yaw"]})
            continue
        if not s["turn"]:                                            # as is
            pics.append(src)
            continue
        n = f"team_{job['id']}_{i}_src.png"                          # sent with the job
        g = outfit_graph({"prompt": s["turn"]}, n, None)             # Qwen-Image-Edit, the turn words only
        g["8"]["inputs"]["seed"] = seed + i                          # one seed per maid
        g["10"]["inputs"]["filename_prefix"] = f"team_{job['id']}_{i}_edit"   # traceable
        o = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {n: base64.b64encode(src).decode()}}, WAIT_S,
                         gpu_id="ai-02/0")                           # the edit card
        en = f"team_{job['id']}_{i}_edit.png"                        # every edit gets the 2.5D pass (owner rule)
        sg = style_graph({"pass_prompt": s["pass_prompt"], "pass_negative": job["pass_negative"]}, en, seed + i + 100, st)
        sg["10"]["inputs"]["filename_prefix"] = f"team_{job['id']}_{i}_25d"   # traceable
        o2 = gpu_mgmt.run(st["kind"], {"workflow": sg, "images": {en: base64.b64encode(gpu_mgmt.fetch(_first(o))).decode()}},
                          WAIT_S, gpu_id=None)               # the Anima card
        pics.append(gpu_mgmt.fetch(_first(o2)))                      # turned + 2.5D, cut out
        steps.append({"slot": i, "edit_gpu_job_id": o.get("job_id"), "style_25d_gpu_job_id": o2.get("job_id")})
    comp = team_compose.paste(pics, job["layout"])                   # paste by the layout (no AI)
    cn = f"team_{job['id']}_comp.png"                                # sent with the pass
    lg = light_graph(job, cn, seed)                                  # light 2.5D, faces kept
    imgs = {cn: base64.b64encode(comp).decode()}                     # the pasted picture
    if job["layout"].get("seam_px"):                                 # + the joins to repaint (owner 11-29: white rims)
        imgs[seam_name(cn)] = base64.b64encode(team_compose.seams(pics, job["layout"])).decode()
    o = gpu_mgmt.run(st["kind"], {"workflow": lg, "images": imgs}, WAIT_S, gpu_id=None)
    d = asset.root() / "teams"                                       # ASSET_ROOT/teams
    d.mkdir(parents=True, exist_ok=True)                             # first one: create it
    p = d / f"team_{job['id']}.png"                                  # one file per job
    p.write_bytes(gpu_mgmt.fetch(_first(o)))                         # the team picture
    maid_ids = [s["maid_id"] for s in job["slots"]]                  # who is in it
    lay = job["layout"]                                              # the layout used
    record = {"image": p.name, "render_job_id": job["id"], "kind": "team", "maid_ids": maid_ids, "layout": lay,
              "slots": job["slots"], "steps": steps, "seed": seed, "trigger": job["trigger"],
              "light_25d": {"gpu_job_id": o.get("job_id"), "workflow": lg}, "body3d": bodies, "created_at": int(time.time() * 1000)}
    p.with_suffix(".json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")   # next to it (to S3 too)
    r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                   json={"path": str(p), "kind": "team", "team": {"maid_ids": maid_ids, "layout": lay["code"]},
                         "model": ("approved_pose_pictures" if job.get("compose_only") else "anypose+pose3d+head25d+hires" if bodies else "qwen_image_edit_2511_lightning+style_25d") + "+team_light_25d", "seed": seed,
                         "prompt": job["trigger"], "style": "mymaid25d", "width": lay["width"], "height": lay["height"],
                         "gpu_job_id": o.get("job_id")})             # pending; the API copies it (and the .json) to S3, then the DB
    r.raise_for_status()                                             # registered
    log.info("job %s (team): registered", job["id"])                 # ids only


def run_poses(job: dict) -> None:                                    # kind "poses" (owner 11-29): a maid's pose pictures, both sides
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # negative extra
    pw, hw, ps = job["pose_3d"], job["pass_25d_head"], job["set"]   # AnyPose, head-kept 2.5D, the pose set
    c = {**pw["config"], **ps["pose"]}                               # the set's own pose
    rm = ps.get("remove") or {}                                      # e.g. no bag
    src = Path(job["src"]).read_bytes()                              # her newest approved picture
    neg = ", ".join(x for x in (job["negative"], st["negative_extra"], rm.get("negative")) if x)
    d = asset.root() / "maids" / job["maid_id"]; d.mkdir(parents=True, exist_ok=True)
    for i, yaw in enumerate(ps["yaws"]):                             # one picture per angle
        seed = random.randint(1, 2**31 - 1)
        tag = f"pose_{job['id']}_{ps['code']}_{yaw}"
        body = body3d.render(c["model"].format(gender=job.get("gender", "female")), c["animation"], c["frame"], yaw,
                             c["width"], c["height"])               # raises: unknown body / sha256 -> job failed
        yw = (ps.get("yaw_words") or {}).get(str(yaw), "")            # owner 11-30: own pose words per angle (face left / right)
        posed, s1 = pose_3d(src, body, pw, seed, tag, f"{rm.get('pose_words', '')} {yw}".strip(), job.get("outfit"),
                            card=ps.get("anypose_prompt"))           # owner 11-30: fight sets drop "keep anything held in the hands"
        words = f"{job['prompt']}, {yw}" if yw else job["prompt"]    # the 2.5D pass keeps the same pose words
        fin, s2 = head_keep_pass(posed, words, neg, hw, seed + 1, (c["width"], c["height"]), tag, job.get("outfit"))
        fin, s3 = trim_rim(posed, fin, pw, tag); s2.append(s3)       # no white rim, clean hair gaps (owner 11-29)
        p = d / f"{tag}.png"; p.write_bytes(fin)                     # next to her pictures
        with Image.open(p) as im:
            W, H = im.size
        variant = None if job.get("main") else f"{ps['code']}_{yaw}"  # e.g. stand_-35; main: a new main picture (owner 11-29)
        p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "poses",
            "maid_id": job["maid_id"], "src": job["src"], "src_asset_id": job.get("src_asset_id"), "variant": variant,
            "prompt": job["prompt"], "pass_prompt": job["prompt"], "negative": neg, "seed": seed, "width": W, "height": H,
            "body3d": body, "steps": [s1, *s2], "created_at": int(time.time() * 1000)}, ensure_ascii=False, indent=1), encoding="utf-8")
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                       json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
                             "model": "anypose+pose3d+head25d+hires", "seed": seed, "style": "mymaid25d", "variant": variant,
                             "outfit_kind": job.get("src_outfit_kind"),   # the clothes of her source picture (0032)
                             "outfit_code": job.get("src_outfit_code"),   # the outfit of her source picture (0033)
                             "width": W, "height": H, "gpu_job_id": s2[0]["gpu_job_id"]})   # pending; API -> S3 -> DB
        r.raise_for_status()
        log.info("job %s (poses) maid %s: %s registered", job["id"], job["maid_id"], variant)


def by_height(fin: bytes, h: dict) -> tuple[bytes, dict]:          # owner 11-30: figures differ in height (as era_height.py 11-27)
    """Scale the cut-out person by his height / the era's tallest and stand him on the shared ground line."""
    import io                                                        # picture bytes
    im = Image.open(io.BytesIO(fin)).convert("RGBA"); W, H = im.size
    a = im.getchannel("A"); x0, y0, x1, y1 = a.getbbox()             # the person
    px = a.load()                                                    # alpha values
    rows = [sum(1 for x in range(x0, x1, 2) if px[x, y] > 128) * 2 for y in range(y0, y1)]   # opaque width per row
    top = next((i for i, w in enumerate(rows) if w > W * 0.06), 0) + y0   # head top: first wide row (thin spears skipped)
    body = im.crop((x0, y0, x1, y1))                                 # keep everything: head top and raised weapons (owner 12-01)
    th = int(H * h["fill"] * h["cm"] / h["tallest_cm"])              # his height on the shared canvas
    k = th / max(1, y1 - top)                                        # scale from his measured height (thin spears skipped)
    body = body.resize((max(1, int(body.width * k)), max(1, int(body.height * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))                 # same size, transparent
    canvas.alpha_composite(body, ((W - body.width) // 2, int(H * h["ground"]) - body.height))   # feet on the same ground line
    out = io.BytesIO(); canvas.save(out, "PNG")
    return out.getvalue(), {"step": "by_height", **h, "scale": round(k, 4)}


def run_figure(job: dict) -> None:                                   # kind "figure" (owner 11-30): one figure, every yaw
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # negative extra
    pw, hw, ps = job["pose_3d"], job["pass_25d_head"], job["set"]   # AnyPose, head-kept 2.5D, stand set
    c = {**pw["config"], **ps["pose"], **(job.get("model3d") or {})}   # base_{gender}_idle / Idle_Armature / 1; rifts: mask glb (owner 12-01)
    d = asset.root() / "figures" / job["era"] / job["figure_id"]; d.mkdir(parents=True, exist_ok=True)
    if job.get("src"):                                               # owner 11-30: other angles from his chosen picture
        base = Path(job["src"]["path"]).read_bytes()                 # image 1 of AnyPose
        s0 = {"step": "src", "asset_id": job["src"]["asset_id"], "path": job["src"]["path"]}
    elif job.get("base_wf"):                                         # owner 12-03: the era's own first-picture workflow (sanguo: Qwen-Image-2512)
        bw = job["base_wf"]                                          # the whole workflow (graph + gpu kind + card)
        g = copy.deepcopy(bw["graph"]["graph"])                      # fresh copy of its graph
        for node in g.values():                                      # notes are not for ComfyUI
            node.pop("_note", None)
        g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = job["prompt"], job["negative"]   # same words as the Anima path
        seed = random.randint(1, 2**31 - 1); g["8"]["inputs"]["seed"] = seed
        g["10"]["inputs"]["filename_prefix"] = f"figure_{job['id']}_base"
        o = gpu_mgmt.run(bw["gpu_kind"], {"workflow": g, "images": {}}, WAIT_S, gpu_id=bw["gpu_id"])   # its own card
        base = gpu_mgmt.fetch(_first(o))                             # image 1 of AnyPose
        (d / f"figure_{job['id']}_base.png").write_bytes(base)       # kept, never registered (not 3D-controlled)
        s0 = {"step": "txt2img", "gpu_job_id": o.get("job_id"), "seed": seed, "unet": g["1"]["inputs"]["unet_name"],
              "workflow": g}
    else:                                                            # first picture: from his own words
        g = new_maid_graph(job)                                      # Anima txt2img with the figure prompt
        if job["lora"] == "none":                                    # B: no maid LoRA anywhere
            _no_lora(g)
        seed = random.randint(1, 2**31 - 1); g["8"]["inputs"]["seed"] = seed
        hs = _hires(g, job.get("hires"))                             # hi-res second pass (same as a maid's first picture)
        g["10"]["inputs"]["filename_prefix"] = f"figure_{job['id']}_base"
        o = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {}}, WAIT_S)   # same kind as new_maid
        base = gpu_mgmt.fetch(_first(o))                             # image 1 of AnyPose
        (d / f"figure_{job['id']}_base.png").write_bytes(base)       # kept, never registered (not 3D-controlled)
        s0 = {"step": "txt2img", "gpu_job_id": o.get("job_id"), "seed": seed, "lora": job["lora"], "workflow": g,
              **({"hires": hs} if hs else {})}
    neg = f"{job['negative']}, {st['negative_extra']}"
    mk = job.get("mask_keep")                                        # owner 12-02 (probe 6)
    if mk and job.get("src"):                                        # describe the mask of image 1, put it in both prompts
        import io                                                    # picture bytes
        from helper import face                                      # Gemma (PNG, same helper as the head-shot maid)
        im = Image.open(io.BytesIO(base)).convert("RGBA"); bb = im.getbbox()
        hd = im.crop((bb[0], bb[1], bb[2], bb[1] + int((bb[3] - bb[1]) * mk["head_share"])))   # his head (share from the setting)
        w = Image.new("RGBA", hd.size, "white"); w.alpha_composite(hd); b = io.BytesIO(); w.convert("RGB").save(b, "PNG")
        desc = face.ask(mk["ask"], b.getvalue()).rstrip(".")         # e.g. "White, porcelain, angular, cracked, golden lines ..."
        job = {**job, "prompt": job["prompt"].replace(mk["text"], mk["words"].format(desc=desc)),
               "anypose_prompt": job["anypose_prompt"].replace(mk["text"], mk["anypose"].format(desc=desc))}
        neg = f"{neg}, {mk['negative']}"                             # 2.5D: no open mouth / teeth / other mask
        s0["mask_desc"] = desc                                       # recorded in the picture's .json
    for yaw in ps["yaws"]:                                           # e.g. [0] or -45, 0, 45
        s = random.randint(1, 2**31 - 1)
        tag = f"figure_{job['id']}_{job.get('variant_prefix', '')}{ps['code']}_{yaw}"
        body = body3d.render(c["model"].format(gender=job["gender"]), c["animation"], c["frame"], yaw,
                             c["width"], c["height"])               # glb id + sha256 + pose; raises on a wrong sha256
        yw = (ps.get("yaw_words") or {}).get(str(yaw), "")            # owner 12-01: the set's own words per angle (won / lost)
        posed, s1 = pose_3d(base, body, pw, s, tag, "", job["outfit"], f"{job['anypose_prompt']} {yw}".strip())   # pose from the 3D body + its words
        fin, s2 = head_keep_pass(posed, f"{job['prompt']}, {yw}" if yw else job["prompt"], neg, hw, s + 1, (c["width"], c["height"]), tag, job["outfit"],
                                 lora=job["lora"] == "head_only")   # A: maid LoRA here only; B: none
        if pw["config"].get("figure_trim_rim", True):              # owner 12-01: off for era characters (grey card, the 2.5D cut-out is clean)
            fin, s3 = trim_rim(posed, fin, pw, tag); s2.append(s3)   # no white rim
        ep = int(pw["config"].get("edge_erode_px", 0))               # owner 12-01: pull the cut-out edge in (white rim), no outline from the pose step
        if ep > 0:
            import io                                                # picture bytes
            from PIL import ImageFilter                              # min filter = erode
            ei = Image.open(io.BytesIO(fin)).convert("RGBA"); ei.putalpha(ei.getchannel("A").filter(ImageFilter.MinFilter(2 * ep + 1)))
            eb = io.BytesIO(); ei.save(eb, "PNG"); fin = eb.getvalue(); s2.append({"step": "edge_erode", "px": ep})
        fin, s4 = by_height(fin, job["height"]); s2.append(s4)       # owner 11-30: his own height on the shared canvas
        p = d / f"{tag}.png"; p.write_bytes(fin)
        with Image.open(p) as im:
            W, H = im.size
        if job.get("variant_outfit"):                                # owner 12-01: <outfit>_<pose>, e.g. era_front, battle_won_l45
            variant = slot_name(job["variant_outfit"], ps, yaw)       # owner 12-03: same helper as the queue check
        else:                                                        # jobs queued before 0036: old names, renamed by the migration
            variant = f"{job.get('variant_prefix', '')}{ps['code']}_{yaw}"
        p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "figure",
            "era": job["era"], "figure_id": job["figure_id"], "variant": variant, "prompt": job["prompt"],
            "negative": neg, "outfit": job["outfit"], "lora": job["lora"], "seed": s, "width": W, "height": H,
            "body3d": body, "steps": [s0, s1, *s2], "created_at": int(time.time() * 1000)}, ensure_ascii=False, indent=1),
            encoding="utf-8")                                        # every id and setting of this picture
        model = ("qwen_image_2512" if job.get("base_wf") and not job.get("src") else "anima") + ("" if job["lora"] == "none" else "+mymaid25d@head") + "+anypose+pose3d+head25d+hires"   # owner 12-03: first-picture model recorded
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                       json={"path": str(p), "kind": "figure", "figure_code": job["figure_id"], "variant": variant,
                             "prompt": job["prompt"], "model": model, "seed": s, "style": f"figure_{job['lora']}",
                             "width": W, "height": H, "gpu_job_id": s2[0]["gpu_job_id"]})   # pending; local -> S3 -> DB
        r.raise_for_status()
        log.info("job %s (figure) %s: %s registered", job["id"], job["figure_id"], variant)


PHOTO_MAX = 15 * 1024 * 1024                                         # a Wikimedia photo bigger than this is refused


def run_landmark(job: dict) -> None:                                 # kind "landmark" (owner 12-03): 地標 2.5D, as the 12-03 probe
    wf, c = job["wf"], job["wf"]["config"]                           # workflow + its config
    r = httpx.get(job["photo"].replace("http:", "https:", 1), follow_redirects=True, timeout=60,
                  headers={"User-Agent": "myrealm-admin/1.0"})       # Wikimedia photo (generic client name)
    r.raise_for_status()
    if len(r.content) > PHOTO_MAX:
        raise ValueError("photo too big")                            # type only reaches the log
    im = Image.open(io.BytesIO(r.content)).convert("RGB"); im.thumbnail((c["photo_px"], c["photo_px"]))   # untrusted: decoded as a picture only
    tag = f"landmark_{job['id']}"
    g = copy.deepcopy(wf["graph"])                                   # fresh graph
    g["21"]["inputs"]["image"] = f"{tag}_src.png"                    # image 1 = the photo only (owner 12-03: a style picture leaked into the result)
    g["5"]["inputs"]["prompt"] = c["prompt"].replace("{name}", job.get("name") or "landmark")   # the workflow's prompt with the landmark's English name
    g["7"]["inputs"].update(width=c["width"], height=c["height"])    # size
    g["8"]["inputs"]["seed"] = job["seed"]; g["10"]["inputs"]["filename_prefix"] = tag   # seed; traceable in ComfyUI
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": {f"{tag}_src.png": _png_b64(im)}},
                     WAIT_S, gpu_id=wf["gpu_id"])                    # ai-02/0
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # the RMBG node in use
    rg = {"1": {"class_type": "LoadImage", "inputs": {"image": f"{tag}.png"}},
          "2": {"class_type": st["rmbg"]["class_type"], "inputs": {**st["rmbg"]["inputs"], "image": ["1", 0]}},
          "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": f"{tag}_alpha"}}}   # cut out (grass base kept)
    o2 = gpu_mgmt.run(st["kind"], {"workflow": rg, "images": {f"{tag}.png": base64.b64encode(gpu_mgmt.fetch(_first(o))).decode()}},
                      WAIT_S, gpu_id=None)                           # the RMBG card, as the probe
    d = asset.root() / "landmarks" / job["metro"] / job["landmark"]  # owner path: assets/landmarks/<metro>/<landmark>/
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{job['id']}.png"                                       # uuid7 = time order
    p.write_bytes(gpu_mgmt.fetch(_first(o2)))
    with Image.open(p) as x:
        W, H = x.size
    p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "landmark", "metro": job["metro"],
        "landmark": job["landmark"], "photo": job["photo"], "seed": job["seed"], "step": wf.get("step"), "prompt": g["5"]["inputs"]["prompt"],
        "gpu_job_ids": [o.get("job_id"), o2.get("job_id")], "created_at": int(time.time() * 1000)},
        ensure_ascii=False, indent=1), encoding="utf-8")             # every id and setting of this picture
    httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
               json={"path": str(p), "kind": "media", "variant": job["landmark"], "model": "qwen_image_edit_2511_lightning+rmbg",
                     "seed": job["seed"], "prompt": g["5"]["inputs"]["prompt"], "width": W, "height": H, "gpu_job_id": o.get("job_id"),
                     "pool": {"folder": f"landmarks/{job['metro']}", "source": "landmark_25d"}}).raise_for_status()   # media pool row
    log.info("job %s (landmark) %s/%s: registered", job["id"], job["metro"], job["landmark"])   # ids only


def run_one(job: dict) -> None:                                      # one job, one picture
    kind = job.get("kind", "outfit")                                 # jobs queued before "kind" existed are outfits
    if kind == "landmark":                                           # 地標 2.5D (owner 12-03)
        return run_landmark(job)
    if kind == "team":                                               # several maids -> one picture
        return run_team(job)
    if kind == "poses":                                              # her pose pictures (stand / fight, both sides)
        return run_poses(job)
    if kind == "figure":                                             # an era figure (owner 11-30)
        return run_figure(job)
    src = f"outfit_{job['id']}_src{Path(job['src']).suffix}" if kind == "outfit" else None   # her picture's name
    ref = f"outfit_{job['id']}_ref{Path(job['ref']).suffix}" if job.get("ref") else None   # the photo's name
    images = {n: base64.b64encode(Path(job[k]).read_bytes()).decode()   # sent with the job: any machine can run it
              for n, k in ((src, "src"), (ref, "ref")) if n}         # (0050tech: ai-01 cannot read ai-02's input/)
    g = outfit_graph(job, src, ref) if kind == "outfit" else new_maid_graph(job)   # by kind
    seed = random.randint(1, 2**31 - 1)                          # a new picture each time
    g["8"]["inputs"]["seed"] = seed                              # KSampler is node 8 in both graphs
    hs = _hires(g, job.get("hires")) if kind == "new_maid" else None   # hi-res second pass (same seed), owner 11-29
    g["10"]["inputs"]["filename_prefix"] = f"{kind}_{job['id']}"  # traceable in ComfyUI's output
    if kind == "outfit":                                         # Qwen-Image-Edit: the card that keeps the 20 GB edit model loaded
        out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": images}, WAIT_S, gpu_id="ai-02/0")   # ~10-20 s instead of ~3 min
    else:                                                        # new_maid txt2img: unchanged
        out = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": images}, WAIT_S)   # waits for a GPU and the picture
    f = (out.get("files") or [{}])[0]                            # the one saved image
    if not f.get("url"):                                         # nothing came back
        raise RuntimeError("no image in the result")
    steps = [{"step": "edit" if kind == "outfit" else "txt2img", "gpu_job_id": out.get("job_id"), "seed": seed,
              "template": TEMPLATE[kind], **{k: f.get(k) for k in ("filename", "machine")}, "exec_ms": out.get("exec_ms")}]
    if kind == "outfit" and job.get("pass_prompt") and not job.get("pose_3d"):   # old 2.5D pass (3D jobs use pass_25d_head below)
        st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # recipe (myrealm_01, proven)
        en = f"outfit_{job['id']}_edit.png"                      # the edit result, sent with the pass job
        sg = style_graph(job, en, seed + 1, st)                  # edit seed + 1 (as myrealm_01)
        hs2 = _hires(sg, job.get("pass_hires"))                  # hi-res 2.5D pass: the edit is 832x1216 (owner 11-29)
        sg["10"]["inputs"]["filename_prefix"] = f"{kind}_{job['id']}_25d"   # traceable in ComfyUI's output
        edit_png = gpu_mgmt.fetch(f["url"])                      # the edit picture
        out = gpu_mgmt.run(st["kind"], {"workflow": sg, "images": {en: base64.b64encode(edit_png).decode()}}, WAIT_S,
                           gpu_id=None)                  # Anima card ai-02/2
        f = (out.get("files") or [{}])[0]                        # the 2.5D picture
        if not f.get("url"):
            raise RuntimeError("no image in the 2.5D result")
        steps.append({"step": "style_25d", "gpu_job_id": out.get("job_id"), "seed": seed + 1, "denoise": st["denoise"],
                      "template": "style_25d", **{k: f.get(k) for k in ("filename", "machine")}, "exec_ms": out.get("exec_ms")})
        g = {"edit": g, "style_25d": sg}                         # both graphs go into the record
    body = None                                                  # the body3d record (owner 11-29: every pic must use 3d)
    final = None                                                 # picture bytes after the 3D steps
    if job.get("pose_3d"):                                       # AnyPose on the base body, then 2.5D with the head kept + hi-res
        pw, hw = job["pose_3d"], job["pass_25d_head"]            # the active workflows (config inside)
        c = pw["config"]
        body = body3d.render(c["model"].format(gender=job.get("gender", "female")), c["animation"], c["frame"],
                             c["body_yaw"], c["width"], c["height"])   # raises: unknown body / sha256 -> job failed
        posed, s1 = pose_3d(gpu_mgmt.fetch(f["url"]), body, pw, seed + 2, f"{kind}_{job['id']}", "", job.get("outfit"))
        st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # negative extra
        words = job.get("pass_prompt") or job["prompt"]           # her own words (outfit: the 2.5D words)
        neg = f"{job.get('pass_negative') or job.get('negative')}, {st['negative_extra']}"
        final, s2 = head_keep_pass(posed, words, neg, hw, seed + 3, (c["width"], c["height"]), f"{kind}_{job['id']}", job.get("outfit"))
        final, s3 = trim_rim(posed, final, pw, f"{kind}_{job['id']}"); s2.append(s3)   # no white rim (owner 11-29)
        steps += [s1, *s2]
    styled = any(x.get("step") == "style_25d" for x in steps)    # the 2.5D pass ran
    if kind == "outfit" and styled and hs2:                      # hi-res inside the 2.5D pass
        steps.append(hs2)
    if hs:                                                       # hi-res inside the first picture
        steps.append(hs)
    model = MODEL[kind] + ("+style_25d" if styled else "") + ("+hires" if (hs or (styled and hs2)) else "") + ("+pose3d+head25d+hires" if body else "")   # recorded on the asset
    d = asset.root() / "maids" / job["maid_id"]                  # her folder on ai-02
    d.mkdir(parents=True, exist_ok=True)                         # first one: create it
    p = d / f"{kind}_{job['id']}.png"                            # one file per job
    p.write_bytes(final if final is not None else gpu_mgmt.fetch(f["url"]))   # downloaded from gpu_mgmt (no base64 any more)
    with Image.open(p) as im:                                    # the real size (hi-res: not 832x1216 any more)
        W, H = im.size
    record = {"image": p.name, "render_job_id": job["id"], "gpu_job_id": out.get("job_id"), "kind": kind,
              "maid_id": job["maid_id"], "src": job.get("src"), "ref": job.get("ref"), "prompt": job["prompt"],
              "negative": job.get("negative"), "model": model, "style": STYLE[kind], "seed": seed,
              "width": W, "height": H, "template": TEMPLATE[kind], "workflow": g,
              "gpu": {**{k: f.get(k) for k in ("filename", "mime", "bytes", "machine")}, "exec_ms": out.get("exec_ms")},
              "steps": steps, "pass_prompt": job.get("pass_prompt"),   # edit + 2.5D pass, each with its gpu job id
              "body3d": body,                                    # the base body render that set her pose (owner 11-29)
              "outfit_code": job.get("outfit_code"), "outfit_kind": job.get("outfit_kind"),   # the outfit she wears (Outfits tab)
              "created_at": int(time.time() * 1000)}             # every id and setting of this picture
    p.with_suffix(".json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")   # next to it
    r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                   json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
                         "model": model, "seed": seed, "style": STYLE[kind], "width": W, "height": H,
                         "outfit_kind": "casual" if kind == "new_maid" else job.get("outfit_kind"),   # clothing class (0032): first picture = casual
                         "outfit_code": "casual" if kind == "new_maid" else job.get("outfit_code"),   # the outfit (0033): first picture = her own casual
                         "gpu_job_id": out.get("job_id")})       # pending; the API copies it (and the .json) to S3
    r.raise_for_status()                                         # registered
    log.info("job %s (%s) maid %s: registered", job["id"], kind, job["maid_id"])   # ids only
    if kind == "new_maid" and job.get("headshot"):               # owner 12-02: then put the photo's face + hair on this picture
        run_headshot(job, p)


def run_headshot(job: dict, base: Path) -> None:                     # v4 flow steps 3-6 on a new maid's first picture (owner 12-02)
    import io                                                        # picture bytes
    from helper import face                                          # Gemma (same helper as the photo check)
    h = job["headshot"]                                              # photo, head crop, prompts from the settings
    look = face.ask(h["headshot_look_prompt"], Path(h["photo"]).read_bytes())   # her face + hair as tags
    m = Image.open(base).convert("RGBA")                             # the new maid's first picture (cut out)
    w = Image.alpha_composite(Image.new("RGBA", m.size, "white"), m).convert("RGB")   # on white, as the v4 probe
    bw = io.BytesIO(); w.save(bw, "PNG")                             # image 1 bytes
    seed = random.randint(1, 2**31 - 1)                              # a new picture each time
    t = f"hs_{job['id']}"                                            # file name stem in ComfyUI
    g = outfit_graph({"prompt": h["headshot_edit_prompt"]}, f"{t}_maid.png", f"{t}_head.png")   # image 1 = maid, image 2 = face
    g["8"]["inputs"]["seed"] = seed                                  # KSampler
    g["10"]["inputs"]["filename_prefix"] = f"{t}_edit"               # traceable
    o = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {f"{t}_maid.png": face.b64(bw.getvalue()),
                     f"{t}_head.png": face.b64(Path(h["head"]).read_bytes())}}, WAIT_S, gpu_id="ai-02/0")   # face + hair
    edit = gpu_mgmt.fetch(_first(o))                                 # the edited picture
    outfit = face.ask(h["headshot_outfit_prompt"], edit)             # the clothes she wears now
    words = h["headshot_pass_prompt"].format(head=job["prompt"].split("1girl, solo, ", 1)[0], look=look, outfit=outfit)   # 2.5D words
    neg = f"{job['negative']}, {h['headshot_negative_extra']}"       # her negative + no hair accessories
    with Image.open(io.BytesIO(edit)) as im:
        size = im.size                                               # the edit's size
    fin, s2 = head_keep_pass(edit, words, neg, job["pass_25d_head"], seed + 1, size, t)   # head-kept 2.5D (as v4)
    p = base.with_name(f"headshot_{job['id']}.png")                  # next to her first picture
    p.write_bytes(fin)
    with Image.open(p) as im:
        W, H = im.size                                               # the real size
    p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "headshot",
        "maid_id": job["maid_id"], "photo": h["photo"], "head": h["head"], "base": str(base), "look": look, "outfit": outfit,
        "prompt": words, "negative": neg, "seed": seed, "steps": [{"step": "edit", "gpu_job_id": o.get("job_id"), "seed": seed}, *s2],
        "created_at": int(time.time() * 1000)}, ensure_ascii=False, indent=1), encoding="utf-8")   # how it was made
    r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                   json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "variant": "headshot",
                         "prompt": words, "model": "qwen_edit_2511+head25d+hires", "seed": seed, "style": "mymaid25d",
                         "outfit_kind": "casual", "outfit_code": "casual", "width": W, "height": H,
                         "gpu_job_id": o.get("job_id")})              # pending, on the new maid
    r.raise_for_status()                                             # registered
    log.info("job %s (headshot) maid %s: registered", job["id"], job["maid_id"])   # ids only


def _loop(n: int, once: bool) -> None:                               # one worker loop: take a job, draw it, repeat
    while True:
        item = get_redis().blpop(QUEUE, timeout=30)                  # wait for a job (several loops share the queue)
        if item is None:                                             # nothing queued
            if once:
                return                                               # --once: done
            continue                                                 # keep waiting
        job = json.loads(item[1])                                    # the job
        get_redis().hset(CURRENT, job["id"], json.dumps({"id": job["id"], "kind": job.get("kind", "outfit"), "loop": n, "job": job},
                                                        ensure_ascii=False))   # "running" for the page; owner 12-03: the whole job, so a restart can put it back
        try:
            run_one(job)                                             # do it
        except Exception as e:  # noqa: BLE001 - one bad job must not stop the worker
            get_redis().rpush(FAILED, json.dumps({**job, "error": type(e).__name__}))   # kept for the admin
            log.warning("job %s failed: %s", job["id"], type(e).__name__)   # type only, never values
        finally:
            get_redis().hdel(CURRENT, job["id"])                     # not running any more
        if once:
            return                                                   # --once: one job


def _loops() -> int:                                                 # how many loops (setting render_loops, owner 11-29 "run more loops")
    try:
        r = httpx.get(f"{API}/api/v1/admin/settings/render_loops", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
        return max(1, int(r.json()["value"])) if r.status_code == 200 else 1
    except Exception:  # noqa: BLE001 - API not up yet: one loop, as before
        return 1


def main() -> None:                                                  # the loops
    import threading                                                 # several jobs at once in gpu_mgmt
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(threadName)s %(message)s")   # journal lines
    once = "--once" in sys.argv                                      # one job then stop (tests, manual runs)
    for v in get_redis().hgetall(CURRENT).values():                  # owner 12-03: jobs a stopped worker was still drawing
        j = json.loads(v).get("job")                                 # the whole job (stored since 12-03)
        if j:
            old = j["id"]; j["id"] = str(uuid7())                    # owner 12-03: fresh id, so its file names never hit pictures already registered
            m = get_redis().hget(META, old)                          # the queue check and renders page read the summary by id
            if m:
                get_redis().hset(META, j["id"], json.dumps({**json.loads(m), "id": j["id"]}, ensure_ascii=False))
            get_redis().lpush(QUEUE, json.dumps(j, ensure_ascii=False))   # back at the front: drawn again first
            log.info("job %s put back after a restart as %s", old, j["id"])   # ids only
    get_redis().delete(CURRENT)                                      # then the running list starts empty
    n = 1 if once else _loops()
    log.info("render worker: %d loop(s)", n)
    ts = [threading.Thread(target=_loop, args=(i, once), name=f"loop{i}", daemon=True) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()                                                     # the loops never end (except --once)


if __name__ == "__main__":
    main()                                                           # python -m worker.render
