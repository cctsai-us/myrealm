"""Owner 2026-11-26 "WHERE IS MY 2.5D": Qwen-Image-Edit output comes out flat anime. Re-render it in our 2.5D look the same way as
the 100 maids: Anima merge + mymaid25d_anima_c_e3 @0.5 (templates/render/new_maid.json), as img2img from the edited picture
(denoise 0.55 keeps pose, outfit and face layout), then RMBG-2.0. kind comfyui_anima, sent once. Args: in_png out_png prompt seed"""
import base64, copy, io, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
import os, time, httpx
def run_pinned(kind, payload, gpu_id, wait_s):                       # POST once with gpu_id, then poll that same job
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": kind, "gpu_id": gpu_id, "input": payload}, headers=h, timeout=60).raise_for_status().json()["id"]
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try:
            j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError:                                      # API restarting: ask again for the same job
            time.sleep(5); continue
        if j["status"] == "done": return j["output"]
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")

SRC, OUT, PROMPT, SEED, DEN = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), float(sys.argv[5])
im = Image.open(SRC).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); buf = io.BytesIO(); bg.convert("RGB").resize((832, 1216)).save(buf, "PNG")
g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/new_maid.json").read_text())["graph"])
for n in g.values(): n.pop("_note", None)
g["5"]["inputs"]["text"] = f"mymaid25d, {PROMPT}, full body, white background, 2.5D semi-realistic anime illustration"
g["6"]["inputs"]["text"] = "lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, flat colors, multiple people"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"to25d_{SEED}.png"}}
g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "to25d"
g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
           "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
g["10"]["inputs"]["images"] = ["30", 0]
try:
    out = run_pinned("comfyui_anima", {"workflow": g, "images": {f"to25d_{SEED}.png": base64.b64encode(buf.getvalue()).decode()}}, "ai-02/2", 1800)
    OUT.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(OUT.name, "ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(OUT.name, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
