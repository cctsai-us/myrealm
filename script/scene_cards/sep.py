"""Owner 2026-11-26 "the mask and the headband look like one piece": make them two things - the headband becomes dark indigo
cloth tied over the top edge of the mask, the mask keeps a clean outline with a thin shadow under the headband. Qwen-Image-Edit
on a 1024 head crop (comfyui_edit, pinned), only the head pasted back, then the Anima 2.5D pass on the whole picture
(comfyui_anima, ai-02/2, denoise 0.35). Args: in_png out_png person_prompt edit_gpu seed"""
import base64, copy, io, json, os, sys, time
from pathlib import Path
import httpx
from PIL import Image, ImageDraw, ImageFilter
SRC, OUT, PERSON, EGPU, SEED = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5])
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render")
def run_pinned(kind, payload, gpu_id, wait_s=1800):
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": kind, "gpu_id": gpu_id, "input": payload}, headers=h, timeout=60).raise_for_status().json()["id"]
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try: j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError: time.sleep(5); continue
        if j["status"] == "done": return j["output"]
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")
def b64(im): b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def tpl(n):
    g = copy.deepcopy(json.loads((TPL / f"{n}.json").read_text())["graph"])
    for v in g.values(): v.pop("_note", None)
    return g
full = Image.open(SRC).convert("RGBA"); W, H = full.size; white = Image.new("RGBA", full.size, "white"); white.alpha_composite(full); rgb = white.convert("RGB")
# head box: the bright mask is the whitest blob in the top quarter
import numpy as np
A = np.asarray(rgb).astype(int); top = A[: H // 4]; ys, xs = np.nonzero((top.min(-1) > 200) & (np.asarray(full)[: H // 4, :, 3] > 200))
cx, cy = int(np.median(xs)), int(np.median(ys)); side = 300; box = (max(0, cx - side // 2), max(0, cy - side // 2), min(W, cx + side // 2), min(H, cy + side // 2))
head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS)
try:
    g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = f"sep_{SEED}.png"; del g["22"]
    for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["5"]["inputs"]["prompt"] = ("Make the headband and the mask clearly two separate things: recolor the cloth headband to dark indigo blue, tied around the "
        "head over the top edge of the white mask with the knot at the side, with a thin shadow where it overlaps the mask. Keep the white mask exactly "
        "the same (smooth, narrow blue glowing eye slits, thin mouth line, gold crack through the right eye) with a clean outline. Keep hair, neck, "
        "clothes, framing and art style exactly the same; do not zoom.")
    g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = 1024; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "sep"
    out = run_pinned("comfyui_edit", {"workflow": g, "images": {f"sep_{SEED}.png": b64(head)}}, EGPU)
    newhead = Image.open(io.BytesIO(base64.b64decode(out["files"][0]["b64"]))).convert("RGB").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    m = Image.new("L", newhead.size, 0); ImageDraw.Draw(m).ellipse((20, 20, newhead.width - 20, newhead.height - 20), fill=255); m = m.filter(ImageFilter.GaussianBlur(12))
    rgb.paste(newhead, box[:2], m)
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {PERSON}, dark indigo headband tied over the top edge of the white mask, full body, white background, 2.5D semi-realistic anime illustration"
    g["6"]["inputs"]["text"] = "lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, flat colors, multiple people, white headband"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"sep25_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.35; del g["7"]; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "sep25"
    g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
               "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
    g["10"]["inputs"]["images"] = ["30", 0]
    out = run_pinned("comfyui_anima", {"workflow": g, "images": {f"sep25_{SEED}.png": b64(rgb.resize((832, 1216)))}}, "ai-02/2")
    OUT.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(OUT.name, "ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(OUT.name, "failed", type(e).__name__, str(e)[:200], flush=True)
