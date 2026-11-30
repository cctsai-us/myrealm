"""Duel v10 composite (coordinator 21:05 "composite NOW"): maid (shortened jitte, RMBG) left, bandit right, feet on one ground line;
bandit scale chosen so his blade (point 40% from the tip) rests on top of her jitte. Args: maid_rgb bandit_rgba out_png"""
import subprocess, sys
import numpy as np
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
MRGB, BRGBA, FOUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); sys.argv = ["chain", "bandit", str(FOUT.parent)]
exec(src.split("def save(im, name)")[0])
D = FOUT.parent; T = "/home/cctsai/dev/myrealm/script/scene_cards"
short = D / "maid_final_short_rgb.png"                                  # jitte about forearm length: tip moved along the rod
subprocess.run(["python3", "-I", f"{T}/v10_rod.py", str(MRGB), str(short), "323", "123", "522", "143", "205,92,520,172", "17"], check=True)
c = {"1": {"class_type": "LoadImage", "inputs": {"image": "v10f_m.png"}}, "30": RMBG("1"), "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "v10f"}}}
M = run("comfyui_image", c, None, {"v10f_m.png": b64(Image.open(short).convert("RGB"))}).convert("RGBA").resize((832, 1216)); M.save(D / "maid_final_short.png")
B = Image.open(BRGBA).convert("RGBA").resize((832, 1216))
def feet(im): a = np.asarray(im)[..., 3]; return int(np.nonzero(a.max(1) > 128)[0].max())
fm, fb = feet(M), feet(B)
PB = (114, 178); TG = (423, 121)                                        # bandit blade point / target on top of her jitte (own image coords)
s = (fm - TG[1]) / (fb - PB[1]); Bs = B.resize((round(832 * s), round(1216 * s)), Image.LANCZOS)
G, MX = 1300, 60
import os
GAP = int(os.environ.get("GAP", "30"))                                  # bodies apart (owner: no contact needed, same ground level)
am = np.asarray(M)[..., 3] > 128; ab = np.asarray(Bs)[..., 3] > 128
mr = max(np.nonzero(am[r])[0].max() for r in range(420, 1150) if am[r].any())          # maid body right edge below her raised arm
bl = min(np.nonzero(ab[r])[0].min() for r in range(round(420 * s), round(1150 * s)) if ab[r].any())   # bandit body left edge
BX = MX + mr + GAP - bl; BY = G - round(fb * s)
W = max(BX + Bs.width, MX + 832) + 20
cv = Image.new("RGBA", (W, G + 40), (0, 0, 0, 0)); cv.alpha_composite(Bs, (BX, BY)); cv.alpha_composite(M, (MX, G - fm))
bb = cv.getbbox(); cv = cv.crop((max(0, bb[0] - 24), max(0, bb[1] - 24), min(W, bb[2] + 24), min(G + 40, bb[3] + 24))); cv.save(FOUT)
log("feet maid", fm, "bandit", fb, "scale %.3f" % s, "BX", BX, "size", cv.size)
