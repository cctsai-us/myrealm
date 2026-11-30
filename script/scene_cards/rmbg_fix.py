"""Fix the duel cut-out: my white-threshold alpha punched holes in the maid's white kosode. Re-cut with RMBG-2.0 (comfyui_image ai-02/3)
from the same picture on white. Args: in_png out_png"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
IN, OUTP = sys.argv[1], sys.argv[2]; sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
flatim = flat(Image.open(IN))
g = {"1": {"class_type": "LoadImage", "inputs": {"image": "rf.png"}}, "30": RMBG("1"), "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "rmbgfix"}}}
run("comfyui_image", g, "ai-02/3", {"rf.png": b64(flatim)}).save(OUTP); log(Path(OUTP).name, "ok")
