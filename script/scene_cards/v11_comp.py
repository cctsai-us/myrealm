"""Duel v11 composite: maid (left) + bandit (right) on ONE ground plane (each figure's lowest sole on the floor line; lunges allowed).
Maid's jitte rod shortened to ROD_END (alpha cut + rounded iron tip). Bandit scale/offset chosen so his blade point PB lands on her rod point PM.
Specks removed. Args: maid_rgba bandit_rgba out_png ; env PM=x,y PB=x,y ROD_END=x ROD_Y=y0,y1"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
M = Image.open(sys.argv[1]).convert("RGBA").resize((832, 1216)); B = Image.open(sys.argv[2]).convert("RGBA").resize((832, 1216)); OUT = sys.argv[3]
PM = tuple(int(v) for v in os.environ["PM"].split(",")); PB = tuple(int(v) for v in os.environ["PB"].split(","))
RE = int(os.environ.get("ROD_END", "0")); RY = tuple(int(v) for v in os.environ.get("ROD_Y", "116,146").split(","))
if RE:                                                                 # shorten her rod: cut right of RE in the rod band, add a rounded tip of the rod's own thickness
    a = np.asarray(M).copy(); colA = a[RY[0]:RY[1], RE - 20, 3] > 128; ys = np.nonzero(colA)[0]; cy = RY[0] + int(ys.mean()); r = max(4, (ys.max() - ys.min()) // 2)
    col = tuple(int(v) for v in np.median(a[cy - 2:cy + 3, RE - 30:RE - 5, :3].reshape(-1, 3), 0))
    a[RY[0]:RY[1], RE:, 3] = 0; M = Image.fromarray(a); d = ImageDraw.Draw(M); d.ellipse([RE - r, cy - r, RE + r, cy + r], fill=col + (255,)); print("rod tip r", r, "cy", cy)
def feet(im): al = np.asarray(im)[..., 3] > 128; return int(np.nonzero(al.max(1))[0].max())
fm, fb = feet(M), feet(B)
s = (fm - PM[1]) / (fb - PB[1]); Bs = B.resize((round(832 * s), round(1216 * s)), Image.LANCZOS)
G, MX = 1300, 60; MY = G - fm; BY = G - round(fb * s); BX = round(MX + PM[0] - PB[0] * s)
Wc = max(BX + Bs.width, MX + 832) + 40
cv = Image.new("RGBA", (Wc, G + 40), (0, 0, 0, 0)); cv.alpha_composite(M, (MX, MY)); cv.alpha_composite(Bs, (BX, BY))
ca = np.asarray(cv).copy(); op = ca[..., 3] > 6; lab, n = ndimage.label(op); sz = ndimage.sum(op, lab, range(1, n + 1)); ca[np.isin(lab, 1 + np.nonzero(sz < 400)[0]), 3] = 0
cv = Image.fromarray(ca); bb = cv.getbbox(); cv = cv.crop((max(0, bb[0] - 24), max(0, bb[1] - 24), min(Wc, bb[2] + 24), min(G + 40, bb[3] + 24))); cv.save(OUT)
am = np.asarray(M)[..., 3] > 128; ab = np.asarray(Bs)[..., 3] > 128
mr = max(np.nonzero(am[y])[0].max() for y in range(400, 1100) if am[y].any()) + MX
bl = min(np.nonzero(ab[y])[0].min() for y in range(round(450 * s), round(1100 * s)) if ab[y].any()) + BX
print(OUT, cv.size, "scale %.3f" % s, "body gap", bl - mr)
