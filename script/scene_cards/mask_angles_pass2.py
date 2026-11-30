"""2.5D pass v2 for the angle edits (first pass named the crack in the positive prompt -> drew a second crack, sharpened the nose, added lips).
Crack/face words only in the negative; plain masks get the no-face prompt (masks5_pass_nf.py); gold crack pasted back from the edit. Picks up new
*_edit.png in run1/ as they appear, writes run1/v2/<name>.png. Anima on ai-02/2. Args: run_dir"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ARGV = list(sys.argv); RUN = Path(sys.argv[1]); V2 = RUN / "v3"; V2.mkdir(exist_ok=True); sys.argv = ["chain", "bandit", str(V2)]; exec(src.split("def save(im, name)")[0])
PLAIN = "smooth featureless mask surface with flat angular facets, no nose shape, no lips, only a thin straight line for the mouth"
DESC = {"1_white": f"plain white full-face mask with narrow blue-glowing eye slits, {PLAIN}", "2_gray": f"plain medium gray full-face mask with narrow blue-glowing eye slits, {PLAIN}",
        "3_crimson": f"plain crimson red full-face mask with narrow blue-glowing eye slits, {PLAIN}",
        "4_fox": "white kitsune fox mask with red markings and a small black nose", "5_oni": "white hannya oni mask with two horns, a black hair band and fangs"}
NEG = ("crack, cracks, gold line, kintsugi, scratches, extra markings, forehead marking, red stripes on forehead, red dot on forehead, tongue, drip, strap, clip, buckle, ornament, person, girl, woman, man, skin, hair, human eyes, eyelashes, lips, nostrils, human face, realistic face, "
       "anime girl, flat color, lowres, blurry, text, watermark, broken edge")
def gold(im):
    a = np.asarray(im.convert("RGB")).astype(int); r, g_, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 130) & (g_ > 95) & (b < 120) & (r - b > 50) & (r - g_ < 75) & (g_ - b > 25)
def pick(cards):   # strict round robin over the cards, shared by all watcher processes (lock file)
    import fcntl
    with open("/home/cctsai/dev/myrealm/script/scene_cards/pass_rr.txt", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0); n = int(f.read() or 0); f.seek(0); f.truncate(); f.write(str(n + 1))
    return cards[n % len(cards)]
def protect(ed):  # eye holes + mouth line (dark, measured max<70) and gold crack, grown so the pass leaves them and their rims alone
    a = np.asarray(ed).astype(int); obj = a.min(-1) < 235
    k = ((a.max(-1) < 70) & ndimage.binary_erosion(obj, iterations=8)) | gold(ed)
    return ndimage.binary_fill_holes(ndimage.binary_dilation(k, iterations=10))
def one(e):
    name = e.name[:-9]; mid = "_".join(name.split("_")[1:3]); seed = 1611000 + (abs(hash(name)) % 9000) + (5000 if (RUN / "repass.txt").exists() and name in (RUN / "repass.txt").read_text().split() else 0)
    rej = RUN / "rejects.txt"
    if rej.exists() and name in rej.read_text().split(): return   # edit already rejected at review: no pass
    rp = RUN / "repass.txt"; again = rp.exists() and name in rp.read_text().split()   # pass rejected at review: new seed, old kept as _rej1
    if again and (V2 / f"{name}.png").exists() and not (V2 / f"{name}_rej1.png").exists(): (V2 / f"{name}.png").rename(V2 / f"{name}_rej1.png")
    if (V2 / f"{name}.png").exists(): return   # already passed (restart-safe)
    try:
        ed = Image.open(e).convert("RGB")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, a single {DESC[mid]}, object only, product shot, no person, white background"
        g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "angq"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"angq_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        pr = protect(ed); nm = Image.fromarray(((~pr) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))   # white = redraw
        g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"angqm_{seed}.png", "channel": "red"}}
        g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
        g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
        g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]
        cards = open("/home/cctsai/dev/myrealm/script/scene_cards/pass_cards.txt").read().split(); p = run("comfyui_anima", g, pick(cards), {f"angq_{seed}.png": b64(ed), f"angqm_{seed}.png": b64(nm.convert("RGB"))}).convert("RGBA"); p.save(V2 / f"{name}_pass.png")
        m = Image.fromarray((pr * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(2))
        out = p.copy(); out.paste(Image.merge("RGBA", (*ed.split(), p.getchannel("A"))), (0, 0), m); out.save(V2 / f"{name}.png"); log(name, "v2 ok")
    except Exception as x:  # noqa: BLE001
        log(name, "v2 failed", type(x).__name__, str(x)[:200])
done = set(); ex = ThreadPoolExecutor(3); idle = 0
while idle < (360 if "--gate" in ARGV else 90):
    rp = RUN / "repass.txt"
    if rp.exists(): done -= {f"{n}_edit.png" for n in rp.read_text().split() if not (V2 / f"{n}_rej1.png").exists()}   # stop 30 min after the last new edit
    ap = RUN / "approved.txt"; gate = "--gate" in ARGV   # gated runs: only edits approved at review get a pass
    new = [e for e in sorted(RUN.glob("*_edit.png"), key=lambda e: (not e.name.startswith(("mask_4", "mask_5")), e.name)) if e.name not in done and (not gate or (ap.exists() and e.name[:-9] in ap.read_text().split()))]
    for e in new: done.add(e.name); ex.submit(one, e)
    idle = 0 if new else idle + 1; time.sleep(20)
ex.shutdown(wait=True); log("DONE")
