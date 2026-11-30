"""Duel v10 step 4: composite two transparent figures (maid left, bandit right) on one ground line, same scale (both AnyPose outputs came from
832x1216 approved sprites of the same scale). Feet = lowest opaque row of each. Args: maid_png bandit_png maid_x bandit_x out_png [bandit_scale]"""
import sys
import numpy as np
from PIL import Image
M, B, MX, BX, OUT = Image.open(sys.argv[1]).convert("RGBA"), Image.open(sys.argv[2]).convert("RGBA"), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
S = float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
if S != 1.0: B = B.resize((round(B.width * S), round(B.height * S)), Image.LANCZOS)
def feet(im): a = np.asarray(im)[..., 3]; rows = np.nonzero(a.max(1) > 128)[0]; return rows.max()
W, H, G = 1700, 1300, 1260
cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
cv.alpha_composite(M, (MX, G - feet(M))); cv.alpha_composite(B, (BX, G - feet(B)))
bb = cv.getbbox(); cv = cv.crop((max(0, bb[0] - 30), max(0, bb[1] - 30), min(W, bb[2] + 30), H - 10)); cv.save(OUT)
print(OUT, cv.size, "feet maid", feet(M), "bandit", feet(B))
