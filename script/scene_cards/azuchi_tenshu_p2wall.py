"""Fix azuchi_tenshu p2 (owner-approved 2026-11-27): replace the crenellation-like low walls along the bottom with Japanese tiled-roof walls.
Per delivered p2 seed: Qwen-Edit (plain, ai-02/0) on the 2.5D full image -> Anima 2.5D pass (low denoise) + x4 -> _dk2 -> 3 crops. Originals untouched.
Args: out_dir edit_seed_offsets(comma)"""
import os, sys, glob
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
T = "/home/cctsai/dev/myrealm/script/scene_cards/"
OUT = Path(sys.argv[1]); OFFS = [int(x) for x in sys.argv[2].split(",")]
src = open(T + "azuchi_tenshu.py").read()
# reuse azuchi_tenshu.py helpers/prompts (exec only up to the job list), card for edits = ai-02/0
sys.argv = ["azuchi_tenshu", "/dev/null", str(OUT), "ai-02/0", "02", "0", "0"]
exec(src.split("ONLY = set(")[0])
BASE = Path("/media/cctsai/ai-data-02/cctsai/myrealm/azuchi_tenshu")
SEEDS = [int(x) for x in os.environ.get("SEEDS", "1651012,1654002,1656002,1656022").split(",")]
FIX = ("Along the bottom of the picture there are low walls whose top edge is notched like European battlements (crenellations, merlons, square teeth). "
       "Replace every one of those notched low walls with a smooth Japanese castle wall: a plain dark wooden or earthen wall with one continuous sloped black-tiled roof on top, "
       "no notches, no gaps, no square teeth, no white walls. Keep everything else exactly the same: the burning castle keep, the flames, smoke, sparks, the night sky, "
       "the camera angle, the layout and the painted 2.5D anime style.")
def fix(a):
    seed, off = a; es = seed * 10 + off
    if (OUT / f"azuchi_tenshu_02_full_s{seed}w{off}_dk2.png").exists(): return
    try:
        full0 = Image.open(glob.glob(str(BASE / f"r*/azuchi_tenshu_02_full_s{seed}.png"))[0]).convert("RGB"); W, H = full0.size
        small = full0.resize((1344, 896), Image.LANCZOS); done = OUT / f"p02_nowall_s{seed}w{off}.png"
        clean = Image.open(done) if done.exists() else edit(small, FIX, es, (1344, 896))
        clean = clean.convert("RGB").resize((1344, 896)); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {PAGES['02'][3]}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = es + 1; g["10"]["inputs"]["filename_prefix"] = "aztw"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"aztw_{es}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = float(os.environ.get("DEN", "0.35")); del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, os.environ.get("CARD_ANIMA", "ai-02/2"), {f"aztw_{es}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        tag = f"{seed}w{off}"; full.save(OUT / f"azuchi_tenshu_02_full_s{tag}.png"); cut(full, "02", tag, "")
        d = dk2(full); d.save(OUT / f"azuchi_tenshu_02_full_s{tag}_dk2.png"); cut(d, "02", tag, "_dk2"); log(f"p02 s{tag} ok")
    except Exception as e:  # noqa: BLE001
        log(seed, off, "failed", type(e).__name__, str(e)[:150])
with ThreadPoolExecutor(4) as ex: list(ex.map(fix, [(s, o) for o in OFFS for s in SEEDS]))
log("DONE")
