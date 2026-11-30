"""Duel v12 w5: RMBG-2.0 cut-out only (no restyle), sent as comfyui_anima pinned ai-02/2 / ai-01/3 (RMBG node lives on those cards). Args: in_png... (writes <in>_cut.png)"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
INS = [Path(p) for p in sys.argv[1:]]; sys.argv = ["chain", "bandit", str(INS[0].parent)]
exec(src.split("def save(im, name)")[0])
def one(a):
    k, p = a
    try:
        g = {"20": {"class_type": "LoadImage", "inputs": {"image": f"rb_{p.stem}.png"}}, "30": RMBG("20"),
             "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "duel12rb"}}}
        run("comfyui_anima", g, ("ai-02/2", "ai-01/3")[k % 2], {f"rb_{p.stem}.png": b64(Image.open(p).convert("RGB"))}).save(p.with_name(p.stem + "_cut.png")); log(p.name, "ok")
    except Exception as e:  # noqa: BLE001
        log(p.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(INS)))
log("DONE")
