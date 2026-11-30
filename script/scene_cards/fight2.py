"""Owner 2026-11-26 "any maid. do it now": fight-pose test. Qwen-Image-Edit-2511 redraws one approved maid picture and bandit_02
(masked) in a fighting pose (maid faces right, bandit faces left), RMBG-2.0 alpha, in parallel through gpu_mgmt; then a
side-by-side stand-off composite. Args: maid_png bandit_png out_dir."""
import base64, copy, json, sys
from concurrent.futures import ThreadPoolExecutor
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

MAID, BANDIT, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); INP = Path.home() / "dev/ComfyUI/input"
KEEP = ("Keep the same person exactly: same face{mask}, same hair, same headwear, same clothes and colours, same art style. "
        "Full body from head to feet, both feet visible, plain white background. Modest, no blood, no weapons, no swords.")
JOBS = {"maid_fight": (MAID, "Change only the pose of the woman in image 1: a dynamic martial-arts fighting stance, body turned to face right, "
                       "one fist raised in guard and the other hand ready to strike, knees bent, determined brave expression, keeping her white kosode with the red tasuki cord, indigo hakama, black forearm guards and white headband exactly as in image 1. " + KEEP.format(mask="")),
        "bandit_fight": (BANDIT, "Change only the pose of the masked person in image 1: an aggressive fighting stance, body turned to face left, "
                         "lunging slightly forward, swinging the rolled cloth bundle they carry like a weapon with one hand, the other hand clawed "
                         "and ready, menacing. " + KEEP.format(mask=", same white mask with the gold crack and blue glowing eye slits, same headband"))}
def one(name):
    src_path, prompt = JOBS[name]
    im = Image.open(src_path).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)   # flatten onto white
    src = INP / f"fight_{name}_src.png"; bg.convert("RGB").save(src)
    try:
        g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
        for n in g.values(): n.pop("_note", None)
        g["21"]["inputs"]["image"] = src.name; del g["22"]
        for n in ("5", "6"): g[n]["inputs"].pop("image2")
        g["5"]["inputs"]["prompt"] = prompt; g["8"]["inputs"]["seed"] = 1582777; g["10"]["inputs"]["filename_prefix"] = name
        g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0,
                   "mask_offset": 0, "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
        g["10"]["inputs"]["images"] = ["30", 0]
        out = run_pinned("comfyui_edit", {"workflow": g, "images": {src.name: __import__("base64").b64encode(src.read_bytes()).decode()}}, {"maid_fight": "ai-02/0", "bandit_fight": "ai-02/1"}[name], 1800)
        (OUT / f"{name}.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print(name, "ok", flush=True)
    except Exception as e:  # noqa: BLE001
        print(name, "failed", type(e).__name__, getattr(e, "reason", ""), flush=True)
    finally:
        src.unlink(missing_ok=True)
with ThreadPoolExecutor(2) as ex:
    list(ex.map(one, [n for n in JOBS if not (OUT / f"{n}.png").exists()]))   # skip pictures already made
if all((OUT / f"{n}.png").exists() for n in JOBS):                   # stand-off: maid left, bandit right
    a, b = (Image.open(OUT / f"{n}.png").convert("RGBA") for n in JOBS)
    sheet = Image.new("RGBA", (a.width + b.width - 160, max(a.height, b.height)), (245, 240, 232, 255))
    sheet.alpha_composite(a, (0, 0)); sheet.alpha_composite(b, (a.width - 160, 0))
    sheet.convert("RGB").save(OUT / "standoff.jpg", quality=90); print("standoff ok", flush=True)
print("DONE", flush=True)
