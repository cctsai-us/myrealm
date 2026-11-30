"""Duel v10: close the maid's kosode slit (no calf showing). Anima + mymaid25d repaints ONLY the slit box (SetLatentNoiseMask), rest pasted back.
Args: in_rgb out_rgb box(x0,y0,x1,y1) den seed"""
import json, os, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
IN, FO, BOX, DEN, SEED = Path(sys.argv[1]), Path(sys.argv[2]), tuple(int(v) for v in sys.argv[3].split(",")), float(sys.argv[4]), int(sys.argv[5]); sys.argv = ["chain", "bandit", str(IN.parent)]
exec(src.split("def save(im, name)")[0])
raw = Image.open(IN).convert("RGB").resize((832, 1216))
m = Image.new("L", raw.size, 0); ImageDraw.Draw(m).rectangle(BOX, fill=255)
g = tpl("new_maid"); g["5"]["inputs"]["text"] = os.environ.get("PROMPT") or ("mymaid25d, 2.5D semi-realistic, 1girl, one long light blue-white kosode robe, the robe is closed and overlapping in front, "
    "the cloth fully covers her legs down to the shins, smooth fabric folds, full body, white background")
g["6"]["inputs"]["text"] = os.environ.get("NEGP") or "slit, bare legs, bare skin, calf, thigh, open robe, gap in the robe, trousers, hakama, flat color, lowres, text"
g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "v10s"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"v10s_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"v10sm_{SEED}.png", "channel": "red"}}
g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
out = run("comfyui_anima", g, os.environ.get("ACARD", "ai-02/2"), {f"v10s_{SEED}.png": b64(raw), f"v10sm_{SEED}.png": b64(m.convert("RGB"))}).convert("RGB").resize(raw.size)
fin = raw.copy(); fin.paste(out, (0, 0), m.filter(ImageFilter.GaussianBlur(4))); fin.save(FO); log("slit", SEED, "ok")
