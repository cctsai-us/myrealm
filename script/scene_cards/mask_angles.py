"""Owner 2026-11-26: mask views, L/M/S each drawn separately (camera distance), from the 5 approved fronts.
Qwen-Image-Edit-2511 + multiple-angles LoRA (prompt "<sks> azimuth elevation distance") on ai-02/1 only (LoRA edits grouped on one card, 0050tech) -> 2.5D pass on ai-02/2
-> the edit's gold crack pasted back (pass must not move/redraw it) -> RMBG alpha. New files only. Args: out_dir [mask ids...] [--seed N]"""
import sys, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ARGV = list(sys.argv); SUFFIX = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--suffix=")), ""); OUTD = Path(sys.argv[1]); CARD = next((a.split("=")[1] for a in sys.argv if a.startswith("--card=")), "ai-02/0"); MERGED = "--merged" in sys.argv; ONEJOB = next((a.split("=")[1] for a in sys.argv if a.startswith("--one=")), None); PART = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--part=")), -1); ONLY = [a for a in sys.argv[2:] if not a.startswith("--")]; SEED0 = 1610000 + 100000 * next((int(a.split("=")[1]) for a in ARGV if a.startswith("--reroll=")), 0)
sys.argv = ["chain", "bandit", str(OUTD)]; exec(src.split("def save(im, name)")[0])
SRC = Path("/media/cctsai/ai-data-02/cctsai/myrealm/masks5/angles/src")
MASKS = {"1_white": ("mask_1_white.png", "plain white full-face mask with narrow blue-glowing eye slits, a thin mouth line and a gold kintsugi crack"),
         "2_gray": ("mask_2_gray.png", "plain medium gray full-face mask with narrow blue-glowing eye slits, a thin mouth line and a gold kintsugi crack"),
         "3_crimson": ("mask_3_crimson.png", "plain crimson red full-face mask with narrow blue-glowing eye slits, a thin mouth line and a gold kintsugi crack"),
         "4_fox": ("mask_4_fox_front_p65.png", "white kitsune fox mask with red markings, black nose and a gold kintsugi crack"),
         "5_oni": ("mask_5_oni_front_p65.png", "white hannya oni mask with two horns, black hair band, fangs and a gold kintsugi crack")}
ANG = {"left34": "front-left quarter view eye-level shot", "right34": "front-right quarter view eye-level shot",
       "side": "left side view eye-level shot", "top": "front view elevated shot"}
if "--high" in ARGV: ANG["top"] = "front view high-angle shot"   # 2nd try for the top view (elevated shot failed on plain masks)
DIST = {"L": "close-up", "M": "medium shot", "S": "wide shot"}
def angle_edit(im, prompt, seed):
    g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = f"ang_{seed}.png"; del g["22"]
    for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["50"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "qwen_edit_2511_multiple_angles.safetensors", "strength_model": 1.0}}
    if MERGED: del g["50"]; g["1"]["inputs"]["unet_name"] = "qwen_image_edit_2511_fp8_scaled_lightning_4steps_multiple_angles_merged.safetensors"   # LoRA baked in (0050tech)
    g["4"]["inputs"]["model"] = ["1", 0] if MERGED else ["50", 0]; g["5"]["inputs"]["prompt"] = prompt; g["8"]["inputs"]["seed"] = seed
    g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = 1024; g["10"]["inputs"]["filename_prefix"] = "ang"
    return run("comfyui_edit", g, CARD, {f"ang_{seed}.png": b64(im)}).convert("RGB")
def pass25(im, desc, seed):
    g = tpl("new_maid")
    g["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, a single {desc}, object only, product shot, no person, white background"
    g["6"]["inputs"]["text"] = "person, girl, woman, man, skin, hair, human eyes, eyelashes, lips, nose, nostrils, human face, realistic face, anime girl, flat color, lowres, blurry, text, watermark, broken edge"
    g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "angp"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"angp_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
    g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]
    return run("comfyui_anima", g, "ai-02/2", {f"angp_{seed}.png": b64(im)}).convert("RGBA")
def gold(im):  # gold crack pixels (measured on the fronts: gold R>140, G>100, B<110; red/white excluded)
    a = np.asarray(im.convert("RGB")).astype(int); r, g_, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 130) & (g_ > 95) & (b < 120) & (r - b > 50) & (r - g_ < 75) & (g_ - b > 25)
def job(a):
    i, (mid, ang, d) = a; f, desc = MASKS[mid]; seed = SEED0 + i * 7; name = f"mask_{mid}_{ang}_{d}"
    try:
        e = OUTD / f"{name}_edit.png"
        ed = Image.open(e).convert("RGB") if e.exists() else angle_edit(flat(Image.open(SRC / f)), f"<sks> {ANG[ang]} {DIST[d]}" + (", " + SUFFIX if SUFFIX else ""), seed)
        ed.save(e)
        if "--nopass" in ARGV: log(name, "edit ok"); return   # 2.5D pass done by mask_angles_pass2.py (v3, protected)
        p = pass25(ed, desc, seed + 1); p.save(OUTD / f"{name}_pass.png")
        gm = ndimage.binary_dilation(gold(ed), iterations=2)
        m = Image.fromarray((gm * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.0))
        out = p.copy(); out.paste(Image.merge("RGBA", (*ed.split(), p.getchannel("A"))), (0, 0), m); out.save(OUTD / f"{name}.png"); log(name, "ok")
    except Exception as x:  # noqa: BLE001
        log(name, "failed", type(x).__name__, str(x)[:200])
todo = [(m, a, d) for m in MASKS if not ONLY or m in ONLY for a in ANG for d in DIST]
if "--probe" in sys.argv[2:]: todo = todo[:1]
todo = [(i, t) for i, t in enumerate(todo) if PART < 0 or i % 2 == PART]
if ONEJOB: todo = [(i, t) for i, t in todo if "_".join(t) in ONEJOB.split(",")]
OUTD.mkdir(parents=True, exist_ok=True)
with ThreadPoolExecutor(next((int(a.split("=")[1]) for a in ARGV if a.startswith("--threads=")), 4)) as ex: list(ex.map(job, todo))
log("DONE")
