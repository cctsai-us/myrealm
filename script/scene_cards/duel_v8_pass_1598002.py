"""Duel v6 step 3: 2.5D maid-style pass on the composite (real clash layout + APPROVED weapons). Crop to the fighters and enlarge (small figures
lose detail), protect only the two pasted weapons (tight) and the two heads/mask with SetLatentNoiseMask, paste them back exactly, scale back,
RMBG. Weapons are NOT named in the positive prompt (named + protected things get extra copies). New files. Args: dir denoise seed..."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, DEN, SEEDS = Path(sys.argv[1]), float(sys.argv[2]), [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
ML = json.load(open(DATA / "figures/maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
BL = json.load(open(DATA / "figures/rift/bandits/bandit_01.json"))["identity_lock"]
DC = json.load(open(DATA / "eras/honnoji_1582/era.json"))["dress_code"]
comp = Image.open(P / "composite_clean_s1598002.png").convert("RGB")
wa = np.maximum(np.array(Image.open(P / "layer_naginata_ns.png"))[..., 3], np.array(Image.open(P / "layer_jitte_ns.png"))[..., 3])
keep = Image.fromarray(((wa > 128) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
d = ImageDraw.Draw(keep); d.ellipse((480, 235, 625, 385), fill=255); d.ellipse((915, 225, 1065, 355), fill=255)   # maid head, bandit head + mask
keep.save(P / "keep_v8.png")
BOX = (340, 20, 1220, 900); S = 1216
def one(a):
    i, seed = a
    try:
        crop = comp.crop(BOX).resize((S, S), Image.LANCZOS); kc = keep.crop(BOX).resize((S, S), Image.NEAREST)
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting each other, close combat, full body, white background, "
                                    f"on the left a young adult woman, {ML['hair']}, {ML['headwear']}, white kosode, orange sash, "
                                    f"on the right a man, {BL['hair']}, {BL['headwear']}, {BL['outfit']}")
        g["6"]["inputs"]["text"] = ("flat color, lowres, blurry, extra limbs, extra arms, extra weapons, sword, katana, bare skin, revealing clothes, text, watermark, blonde hair, "
                                    + DC["negative"])
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "dv8"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dv8_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"dv8m_{seed}.png", "channel": "red"}}
        g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
        g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
        paint = Image.eval(kc, lambda v: 255 - v).convert("RGB")
        out = run("comfyui_anima", g, ("ai-02/2", "ai-02/1")[i % 2], {f"dv8_{seed}.png": b64(crop), f"dv8m_{seed}.png": b64(paint)}).convert("RGB").resize((S, S))
        out.paste(crop, (0, 0), kc.filter(ImageFilter.GaussianBlur(2)))                     # approved weapons + heads exactly
        full = comp.copy(); full.paste(out.resize((BOX[2] - BOX[0], BOX[3] - BOX[1]), Image.LANCZOS), BOX[:2]); full.save(P / f"duel_v8c2_d{int(DEN * 100)}_s{seed}_rgb.png")
        c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"dv8c_{seed}.png"}},
             "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                    "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "dv6c"}}}
        run("comfyui_image", c, "ai-02/3", {f"dv8c_{seed}.png": b64(full)}).convert("RGBA").save(P / f"duel_v8c2_d{int(DEN * 100)}_s{seed}.png"); log(seed, DEN, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, list(enumerate(SEEDS))))
log("DONE")
