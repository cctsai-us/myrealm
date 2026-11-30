"""Owner "make sure they are 2.5d!!!": re-run the 2.5D pass on the saved mask edits at a stronger denoise (memory rule: 0.55-0.65; 0.45 was too weak before),
then RMBG and L/M/S sizes. Same prompt/negatives as masks5.py. Args: out_dir denoise tag [files...] (files = *_edit.png stems like blank_front)"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
OUTD, DEN, TAG, STEMS = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4:]
src = open("/home/cctsai/dev/myrealm/script/scene_cards/masks5.py").read()
sys.argv = ["masks5", OUTD, "none"]; exec(src.split("def front(a):")[0])
def run1(a):
    i, stem = a; lid = stem.split("_")[0]; o = LV[lid]
    try:
        e = Image.open(OUT / f"{stem}_edit.png").convert("RGB")
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, a single {o['en']}, object only, product shot, smooth featureless mask surface with flat angular facets, no nose shape, no lips, only a thin straight line for the mouth, no person, white background"
        g["6"]["inputs"]["text"] = "person, girl, woman, man, skin, hair, human eyes, eyelashes, lips, mouth, nose, nostrils, human face, realistic face, sculpted face, chin, anime girl, flat color, lowres, blurry, text, watermark, broken edge"
        g["8"]["inputs"]["seed"] = 1592900 + i; g["10"]["inputs"]["filename_prefix"] = "m5p"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"m5p_{stem}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
        g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        g["10"]["inputs"]["images"] = ["30", 0]
        f = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[i % 2], {f"m5p_{stem}.png": b64(e)}).convert("RGBA")
        f.save(OUT / f"{TAG}_{stem}_full.png"); log(stem, TAG, "ok")
    except Exception as e_:  # noqa: BLE001
        log(stem, TAG, "failed", type(e_).__name__, str(e_)[:200])
with ThreadPoolExecutor(5) as ex: list(ex.map(run1, list(enumerate(STEMS))))
log("DONE")
