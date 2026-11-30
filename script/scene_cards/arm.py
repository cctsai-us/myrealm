"""Owner 2026-11-26 "WHERE ARE THE WEAPONS": put the assigned weapon (site weapon_pool, 04_atago) in the fighter's hands.
Step 1 Qwen-Image-Edit-2511 (comfyui_edit, pinned card) adds the weapon to the 2.5D fight pose; step 2 Anima + mymaid25d LoRA img2img
(comfyui_anima, pinned ai-02/2, denoise 0.45) brings it back to 2.5D; RMBG. Each job sent once; polls the same job on errors.
Args: in_png out_png weapon_en person_prompt edit_gpu seed"""
import base64, copy, io, json, os, sys, time
from pathlib import Path
import httpx
from PIL import Image
SRC, OUT, WEAPON, PERSON, EGPU, SEED = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6])
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render")
def run_pinned(kind, payload, gpu_id, wait_s=1800):                  # POST once with gpu_id, then poll that same job
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": kind, "gpu_id": gpu_id, "input": payload}, headers=h, timeout=60).raise_for_status().json()["id"]
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try: j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError: time.sleep(5); continue
        if j["status"] == "done": return j["output"]
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")
def png_b64(im): b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def tpl(n):
    g = copy.deepcopy(json.loads((TPL / f"{n}.json").read_text())["graph"])
    for v in g.values(): v.pop("_note", None)
    return g
RMBG = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
        "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
im = Image.open(SRC).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); flat = bg.convert("RGB").resize((832, 1216))
try:
    g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = f"arm_{SEED}.png"; del g["22"]
    for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["5"]["inputs"]["prompt"] = (f"The person in image 1 now holds {WEAPON} in a ready fighting grip, the weapon fully visible and correctly held in the hands. "
                                  "Keep the same person, face or mask, hair, headwear, clothes, colours, the same fighting pose, full body and the white background.")
    g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "arm"
    out = run_pinned("comfyui_edit", {"workflow": g, "images": {f"arm_{SEED}.png": png_b64(flat)}}, EGPU)
    armed = Image.open(io.BytesIO(base64.b64decode(out["files"][0]["b64"]))).convert("RGB").resize((832, 1216)); armed.save(OUT.with_name(OUT.stem + "_flat.png"))
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {PERSON}, holding {WEAPON}, full body, white background, 2.5D semi-realistic anime illustration"
    g["6"]["inputs"]["text"] = "lowres, bad anatomy, bad hands, extra fingers, text, watermark, worst quality, low quality, nsfw, flat colors, multiple people, blood"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"arm25_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.45; del g["7"]; g["8"]["inputs"]["seed"] = SEED
    g["10"]["inputs"]["filename_prefix"] = "arm25"; g["30"] = copy.deepcopy(RMBG); g["10"]["inputs"]["images"] = ["30", 0]
    out = run_pinned("comfyui_anima", {"workflow": g, "images": {f"arm25_{SEED}.png": png_b64(armed)}}, "ai-02/2")
    OUT.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(OUT.name, "ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(OUT.name, "failed", type(e).__name__, str(e)[:200], flush=True)
