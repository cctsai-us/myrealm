"""Duel v2: no whole-image 2.5D pass (it turned the jitte into a sword and the mask into a mouth cover). The approved sprites are already 2.5D, so:
1) bandit re-posed alone by Qwen-Edit (ai-02/0) to chop DOWN from above so his pole meets the maid's raised jitte above her head;
2) RMBG-only cut-outs (ai-02/3) of the maid poses and the new bandit poses. New files. Args: out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT = Path(sys.argv[1]); sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
def cut(im, name):
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"{name}.png"}},
         "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
         "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "dcut"}}}
    run("comfyui_image", g, "ai-02/3", {f"{name}.png": b64(im)}).save(OUT / f"{name}_cut.png"); log(name, "cut ok")
src_b = Image.open(R / "b01_naginata_25d_0.55.png").convert("RGBA"); bg = Image.new("RGBA", src_b.size, "white"); bg.alpha_composite(src_b)
base = bg.convert("RGB"); base.thumbnail((1024, 1024)); canvas = Image.new("RGB", (1024, 1024), "white"); canvas.paste(base, ((1024 - base.width) // 2, (1024 - base.height) // 2))
PROMPT = ("Change only his pose: he faces left and chops DOWN hard with his naginata held in both hands high above his head, the long pole slanting from his raised hands "
          "toward the upper LEFT, the curved blade far out at the upper left above head height, as if striking down at someone on his left who blocks from below. "
          "Leaning forward, front foot stepping left. Keep his white full-face mask, hair, indigo headband, blue-green kosode, white trousers with green knee patches, "
          "colours and the naginata exactly the same. Full body, plain white background.")
def bandit(seed):
    try:
        im = edit(canvas, PROMPT, seed, (1024, 1024)).convert("RGB"); im.save(OUT / f"bandit_chop_s{seed}.png"); cut(im, f"bandit_chop_s{seed}")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
def maid(seed):
    try: cut(Image.open(OUT / f"maid_posed_s{seed}.png").convert("RGB"), f"maid_posed_s{seed}")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(6) as ex:
    fs = [ex.submit(maid, s) for s in (1589201, 1589202, 1589203)] + [ex.submit(bandit, s) for s in (1589301, 1589302, 1589303)]
    [f.result() for f in fs]
log("DONE")
