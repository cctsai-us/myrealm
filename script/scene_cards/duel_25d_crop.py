"""2.5D pass that keeps small details: the raw two-fighter edit is cropped to the fighters (+margin) and enlarged to ~1216 px tall before the Anima +
mymaid25d pass (0.5), because at ~400 px per figure the pass repainted the mask and jitte. Then RMBG alone (ai-02/3). New files. Args: dir prefix seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageChops
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, PRE, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
def one(a):
    i, seed = a
    try:
        raw = Image.open(P / f"{PRE}_raw_s{seed}.png").convert("RGB")
        diff = ImageChops.difference(raw, Image.new("RGB", raw.size, "white")).convert("L").point(lambda v: 255 if v > 30 else 0); x0, y0, x1, y1 = diff.getbbox()
        m = 40; box = (max(0, x0 - m), max(0, y0 - m), min(raw.width, x1 + m), min(raw.height, y1 + m)); crop = raw.crop(box)
        H = 1216; W = round(crop.width * H / crop.height / 16) * 16; crop = crop.resize((W, H), Image.LANCZOS)
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 2people, fighting, a young adult woman with brown low twin ponytails and white headband "
                                    "holding a short iron jitte with red grip, a man wearing a smooth white full-face mask covering the whole face, indigo headband, swinging a naginata, "
                                    "dynamic close combat, full body, white background")
        g["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, katana, sword, surgical mask, mouth mask, extra weapons, bare skin, text, watermark, blonde hair"
        g["8"]["inputs"]["seed"] = seed + 3; g["10"]["inputs"]["filename_prefix"] = "dcrop"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dcrop_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
        out = run("comfyui_anima", g, ("ai-02/2", "ai-02/1")[i % 2], {f"dcrop_{seed}.png": b64(crop)}).convert("RGB"); out.save(P / f"{PRE}_25dcrop_s{seed}.png")
        c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"dcropc_{seed}.png"}},
             "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                    "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "dcropc"}}}
        run("comfyui_image", c, "ai-02/3", {f"dcropc_{seed}.png": b64(out)}).convert("RGBA").save(P / f"{PRE}_final_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, list(enumerate(SEEDS))))
log("DONE")
