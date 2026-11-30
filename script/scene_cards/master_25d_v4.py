"""Masks redo (owner: "shapes are all diff ... I want a crack line"). Master = the approved old mask picture (ear fragment painted out only).
2.5D maid-style pass (Anima + mymaid25d) with SetLatentNoiseMask: the real jagged gold crack and the two eye slits are NOT repainted (found by colour,
dilated); they are also pasted back afterwards. The old mask is smooth and rounded, so faceted/low-poly goes in the negative. RMBG for alpha.
Writes master_white_25d_d<den>_s<seed>.png. Args: dir denoise seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, DEN, SEEDS = Path(sys.argv[1]), float(sys.argv[2]), [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
orig = Image.open(P / "master_white_flat.png").convert("RGB"); base = Image.open(P / "master_white_nocrack.png").convert("RGB");   # the model never sees the crack
a = np.array(base).astype(np.int32); R, G, B = a[..., 0], a[..., 1], a[..., 2]
oa = np.array(orig).astype(np.int32); ys_ = np.arange(oa.shape[0])[:, None]
eyes = ((oa.max(axis=2) < 70) | ((oa[..., 2] > 150) & (oa[..., 0] < 120))) & (ys_ < 420)
keep = Image.fromarray((eyes * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))     # only the eye slits are protected now
CRACK = Image.open(P / "master_crack_line.png").convert("RGBA")       # thin crack line on the real crack path                           # the real crack, composited back exactly
paint = Image.eval(keep, lambda v: 255 - v).convert("RGB")
def one(a_):
    i, seed = a_
    try:
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and soft shading, a single smooth rounded white full-face mask, glossy porcelain surface, "
                                    "narrow slanted eye slits with a faint blue glow, a thin straight line for the mouth, clean smooth unmarked surface, object only, "
                                    "product shot, no person, white background")
        g["6"]["inputs"]["text"] = ("person, girl, woman, man, skin, hair, human eyes, eyelashes, lips, nose, nostrils, human face, sculpted face, faceted, low poly, polygon, "
                                    "angular planes, crack, cracks, gold lines, scratches, veins, flat color, lowres, blurry, text, watermark, broken edge")
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "mst"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"mst_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"mstm_{seed}.png", "channel": "red"}}
        g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
        g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
        out = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[i % 2], {f"mst_{seed}.png": b64(base), f"mstm_{seed}.png": b64(paint)}).convert("RGB").resize(base.size)
        out.paste(orig.filter(ImageFilter.UnsharpMask(4, 160, 2)), (0, 0), keep.filter(ImageFilter.GaussianBlur(2))); out.save(P / f"master_white_25d_v4_nocrack_d{int(DEN * 100)}_s{seed}.png"); out = out.convert("RGBA"); out.alpha_composite(CRACK); out = out.convert("RGB")   # eyes + real crack exactly as approved
        c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"mstc_{seed}.png"}},
             "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                    "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "mstc"}}}
        run("comfyui_image", c, "ai-02/3", {f"mstc_{seed}.png": b64(out)}).convert("RGBA").save(P / f"master_white_25d_v4_d{int(DEN * 100)}_s{seed}.png"); log(seed, DEN, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, list(enumerate(SEEDS))))
log("DONE")
