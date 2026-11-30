"""Approved maids -> hi-res copies (owner 11-29: "make it very high res", redo the approved ones, 0.45, configurable).
Each maid's newest approved full-body picture -> pixel upscale by the active maid_base workflow config (hires_scale) ->
Anima + mymaid25d img2img at hires_denoise with her own words (the picture's .json pass_prompt / prompt) -> RMBG cut-out
-> saved next to her pictures + its .json -> registered as a NEW pending asset (old pictures kept, nothing rejected).
Not through the 3D base body yet (the 3D maid flow is still being set up with myrealm_05).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/maid_hires_redo.py [maid_id ...]"""
import base64, copy, json, os, random, sys, time                     # job body, graph, seed, args, record time
from pathlib import Path                                             # files

import httpx                                                         # admin API (reads, register)
from PIL import Image                                                # real size

ROOT = Path(__file__).resolve().parents[1]                           # repo root
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402  the only way to the GPUs

API = "http://localhost:4800/api/v1/admin"                           # this project's admin API
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}                         # never printed
TPL = ROOT / "backend/data/templates/render"
ST = json.loads((TPL / "style_25d.json").read_text(encoding="utf-8"))   # card, RMBG, negative extra
GRAPH = json.loads((TPL / "new_maid.json").read_text(encoding="utf-8"))["graph"]   # Anima + our LoRA


def get(path: str):                                                  # one admin API read
    r = httpx.get(API + path, headers=H, timeout=60); r.raise_for_status(); return r.json()


wf = get("/settings/wf_active")["value"]["maid_base"]                # the maid_base workflow in use
cfg = get(f"/settings/wf.{wf}")["value"]["config"]                   # hires_scale, hires_denoise, hires_upscale_method
neg = f"{get('/settings/new_maid_negative')['value']}, {ST['negative_extra']}"   # the usual negative
newest = {}                                                          # maid id -> newest approved full-body asset
for a in get("/assets?status=approved&kind=full_body&limit=1000"):
    if a.get("maid_id") and (a["maid_id"] not in newest or a["created_at"] > newest[a["maid_id"]]["created_at"]):
        newest[a["maid_id"]] = a
ids = sys.argv[1:] or sorted(newest)                                 # given maids, or every maid with an approved picture
print(f"{len(ids)} maids, config {cfg}", flush=True)

for mid in ids:
    a = newest[mid]                                                  # her picture
    src = Path(a["path"])
    rec = json.loads(src.with_suffix(".json").read_text(encoding="utf-8")) if src.with_suffix(".json").is_file() else {}
    words = rec.get("pass_prompt") or rec.get("prompt") or a.get("prompt") or ""   # her own words
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)                                         # ComfyUI rejects unknown keys
    seed = random.randint(1, 2**31 - 1)
    g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = words, neg
    del g["7"]                                                       # start from her picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": src.name}}
    g["22"] = {"class_type": "ImageScaleBy", "inputs": {"image": ["20", 0], "upscale_method": "lanczos", "scale_by": cfg["hires_scale"]}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["22", 0], "vae": ["3", 0]}}
    g["8"]["inputs"].update(latent_image=["21", 0], denoise=cfg["hires_denoise"], seed=seed)   # low strength: same maid, more detail
    g["30"] = {"class_type": ST["rmbg"]["class_type"], "inputs": {**ST["rmbg"]["inputs"], "image": ["9", 0]}}   # cut out, as her picture
    g["10"]["inputs"].update(images=["30", 0], filename_prefix=f"hires_{a['id']}")
    o = gpu_mgmt.run(ST["kind"], {"workflow": g, "images": {src.name: base64.b64encode(src.read_bytes()).decode()}}, 1800,
                     gpu_id=ST["gpu_id"])                            # the Anima card
    p = src.parent / f"hires_{a['id']}.png"                          # next to her pictures
    p.write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))
    with Image.open(p) as im:
        W, Hh = im.size                                              # real size
    p.with_suffix(".json").write_text(json.dumps({"image": p.name, "kind": "hires_redo", "maid_id": mid, "src": str(src),
        "src_asset_id": a["id"], "prompt": words, "negative": neg, "seed": seed, "config": cfg, "workflow": g,
        "gpu_job_id": o.get("job_id"), "width": W, "height": Hh, "created_at": int(time.time() * 1000)},
        ensure_ascii=False, indent=1), encoding="utf-8")             # every setting of this picture
    r = httpx.post(API + "/assets", headers=H, timeout=120, json={"path": str(p), "kind": "full_body", "maid_id": mid,
        "prompt": words, "model": "anima_merge+mymaid25d_anima_c_e3@0.5+hires", "seed": seed, "style": "mymaid25d",
        "width": W, "height": Hh, "gpu_job_id": o.get("job_id")})   # pending; the API copies it to S3, then the DB
    r.raise_for_status()
    print(f"{mid} -> {p.name} {W}x{Hh} asset {r.json()['id']}", flush=True)
