"""RMBG-2.0 alpha for one RGB picture (comfyui_image, no gpu_id). Args: in_rgb out_rgba"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
I, O = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(I.parent)]; exec(src.split("def save(im, name)")[0])
c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"rb_{I.stem}.png"}}, "30": RMBG("1"), "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "rb"}}}
run("comfyui_image", c, None, {f"rb_{I.stem}.png": b64(Image.open(I).convert("RGB"))}).convert("RGBA").save(O); log("rmbg ok", O.name)
