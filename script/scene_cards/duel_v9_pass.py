"""Duel v9 step B: 2.5D maid-style pass PER FIGHTER. Each fighter (left/right of a vertical split) is cropped, enlarged to 1216 px tall and
re-rendered by Anima + mymaid25d (denoise DEN) with protected boxes (bandit mask/head, jitte) held by SetLatentNoiseMask and pasted back
exactly (2 px feather); the halves are joined at the split; RMBG for alpha. both fighters -> ai-02/2, RMBG -> any image card.
Protected things are not named in the prompt. Args: dir stem split den seed keep_box... (x0,y0,x1,y1 in full-image px)"""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM, SPLIT, DEN, SEED = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
KEEP = sys.argv[6:]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])   # KEEP: "x0,y0,x1,y1" boxes or "L:x,y,...:width" polylines
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
ML = json.load(open(DATA / "figures/maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
BL = json.load(open(DATA / "figures/rift/bandits/bandit_01.json"))["identity_lock"]
raw = Image.open(P / f"{STEM}.png").convert("RGB"); W, H = raw.size
keep = Image.new("L", raw.size, 0); d = ImageDraw.Draw(keep)
for b in KEEP:
    if b.startswith("L:"):
        _, pts, w = b.split(":"); v = [int(x) for x in pts.split(",")]; d.line(list(zip(v[::2], v[1::2])), fill=255, width=int(w), joint="curve")
    else: d.rectangle(tuple(int(v) for v in b.split(",")), fill=255)
NEG = "flat color, lowres, blurry, extra limbs, extra arms, extra hands, katana, sword, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair, ponytail on the man, boots, shoes, trousers on the woman, pants on the woman"
CROPS = {"maid": ((0, 0, SPLIT, H), os.environ.get("ANIMA_CARD", "ai-02/2"), f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 1girl, young adult woman, {ML['hair']}, {ML['headwear']}, "
                  "long light blue-white kosode reaching her shins, orange sash, white shin wraps, straw sandals, one arm raised above her head, the other hand a fist at her chest, fighting stance, full body, white background"),
         "bandit": ((SPLIT, 0, W, H), os.environ.get("ANIMA_CARD", "ai-02/2"), f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 1boy, man, {BL['hair']}, {BL['headwear']}, "
                    "blue-green kosode, loose white trousers with green knee patches, white shin wraps, straw sandals, chopping down with a long wooden pole, fighting stance, full body, white background")}
def one(who):
    box, gpu, words = CROPS[who]; crop = raw.crop(box); h = 1216; w = round(crop.width * h / crop.height / 16) * 16
    up = crop.resize((w, h), Image.LANCZOS); kc = keep.crop(box).resize((w, h), Image.NEAREST)
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = words; g["6"]["inputs"]["text"] = NEG
    g["8"]["inputs"]["seed"] = SEED + (1 if who == "maid" else 2); g["10"]["inputs"]["filename_prefix"] = "v9p"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"v9p_{who}_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"v9pm_{who}_{SEED}.png", "channel": "red"}}
    g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
    g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
    out = run("comfyui_anima", g, gpu, {f"v9p_{who}_{SEED}.png": b64(up), f"v9pm_{who}_{SEED}.png": b64(Image.eval(kc, lambda v: 255 - v).convert("RGB"))}).convert("RGB").resize((w, h))
    out.paste(up, (0, 0), kc.filter(ImageFilter.GaussianBlur(2)))                # protected boxes exactly as before
    return who, box, out.resize(crop.size, Image.LANCZOS)
with ThreadPoolExecutor(2) as ex: parts = list(ex.map(one, ["maid", "bandit"]))
full = raw.copy()
for who, box, out in parts: full.paste(out, box[:2])
seam = raw.crop((SPLIT - 6, 0, SPLIT + 6, H)); full.paste(seam, (SPLIT - 6, 0))       # the seam column stays original
tag = f"{STEM}_p{int(DEN * 100)}_s{SEED}"; full.save(P / f"{tag}_rgb.png")
c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"v9c_{SEED}.png"}},
     "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
            "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
     "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "v9c"}}}
run("comfyui_image", c, None, {f"v9c_{SEED}.png": b64(full)}).convert("RGBA").save(P / f"{tag}.png"); log(SEED, "ok", tag)
