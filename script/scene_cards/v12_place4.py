"""Duel v12_04 layout: canvas 1216x(1152+TOP); maid layer moved down by TOP; front-facing thief (pole below his lower hand erased) rotated ROT deg
clockwise about his lower-hand pole exit, scaled K, placed so his pole line meets the jitte at t=TJ px from its root, his fist D px up the shaft.
Writes bandit/maid layers on the big canvas + geometry json for the weapon drawer. Pure PIL/numpy. Args: bandit_rgba maid_rgba out_dir K ROT D TJ"""
import json, math, sys
import numpy as np
from PIL import Image
B, Mp, OUT = sys.argv[1], sys.argv[2], sys.argv[3]; K, ROT, D, TJ = map(float, sys.argv[4:8]); TOP = 180
W0, H0 = 1216, 1152 + TOP
PF = (318.0, 600.0); S0 = (0.606, -0.796)                                  # pole exit under his lower fist (frame) and pole direction toward his hands
gt = (478.0, 411.0 + TOP); r = (-0.902, -0.431)                             # jitte root (maid fist) and rod direction on the big canvas
a = math.radians(ROT); S = (S0[0] * math.cos(a) - S0[1] * math.sin(a), S0[0] * math.sin(a) + S0[1] * math.cos(a))   # clockwise in image coords
C = (gt[0] + r[0] * TJ, gt[1] + r[1] * TJ); H = (C[0] + S[0] * D, C[1] + S[1] * D)
b = Image.open(B).convert("RGBA").rotate(-ROT, resample=Image.BICUBIC, center=PF, fillcolor=(0, 0, 0, 0))
bs = b.resize((round(832 * K), round(1216 * K)), Image.LANCZOS); ox, oy = round(H[0] - PF[0] * K), round(H[1] - PF[1] * K)
big = Image.new("RGBA", (W0 + 2000, H0 + 2000), (0, 0, 0, 0)); big.alpha_composite(bs, (ox + 1000, oy + 1000)); bl = big.crop((1000, 1000, 1000 + W0, 1000 + H0))
m = Image.open(Mp).convert("RGBA"); ml = Image.new("RGBA", (W0, H0), (0, 0, 0, 0)); ml.alpha_composite(m, (0, TOP))
bl.save(f"{OUT}/bandit4.png"); ml.save(f"{OUT}/maid4.png")
json.dump({"C": C, "H": H, "S": S, "gt": gt, "r": r, "TOP": TOP, "bbox_bandit": bl.getbbox()}, open(f"{OUT}/geom4.json", "w"))
prev = Image.new("RGBA", (W0, H0), (255, 255, 255, 255)); prev.alpha_composite(bl); prev.alpha_composite(ml)
ov = (np.asarray(bl)[..., 3] > 128) & (np.asarray(ml)[..., 3] > 128); print("overlap px", int(ov.sum()), "C", [round(v) for v in C], "H", [round(v) for v in H], "S", [round(v, 3) for v in S])
prev.convert("RGB").save(f"{OUT}/prev4.jpg", quality=85)
