"""Duel v11_02 composite: LEAPING maid (airborne) + bandit, both scale 1.0. Bandit's feet on the floor line G. Maid's height comes from the contact:
her rod point PM meets his blade point PB; her lowest point floats above G (a leap) with a soft ground shadow under her. Args: maid_rgba bandit_rgba out ;
env PM=x,y PB=x,y"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
M = Image.open(sys.argv[1]).convert("RGBA").resize((832, 1216)); BS = float(os.environ.get("BS", "1.0")); B = Image.open(sys.argv[2]).convert("RGBA").resize((832, 1216)); B = B.resize((round(832 * BS), round(1216 * BS)), Image.LANCZOS); OUT = sys.argv[3]
PM = tuple(int(v) for v in os.environ["PM"].split(",")); PB = tuple(round(int(v) * BS) for v in os.environ["PB"].split(","))
def low(im): al = np.asarray(im)[..., 3] > 128; return int(np.nonzero(al.max(1))[0].max())
fm, fb = low(M), low(B); G = 1300
BLIFT = int(os.environ.get("BLIFT", "0")); BX0 = 600; BY = G - fb - BLIFT                                                 # bandit placed first
MY = BY + PB[1] - PM[1]; MX = BX0 + PB[0] - PM[0]                      # maid placed so PM lands on PB
lift = G - (MY + fm); print("maid lowest point above floor:", lift, "px")
xs = [MX, BX0]; ox = -min(xs) + 40; MX += ox; BX = BX0 + ox
W = max(MX + 832, BX + B.width) + 40; H = G + 60
cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
am = np.asarray(M)[..., 3] > 128; cols = np.nonzero(am.any(0))[0]; cx = MX + int(cols.mean()); half = (cols.max() - cols.min()) // 3
sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).ellipse([cx - half, G - 14, cx + half, G + 14], fill=int(110 * max(0.35, 1 - lift / 400)))
sh = sh.filter(ImageFilter.GaussianBlur(9)); shadow = Image.new("RGBA", (W, H), (20, 20, 30, 255)); shadow.putalpha(sh); cv.alpha_composite(shadow)
ab = np.asarray(B)[..., 3] > 128; bcols = np.nonzero(ab[fb - 60:fb].any(0))[0]
sh2 = Image.new("L", (W, H), 0); ImageDraw.Draw(sh2).ellipse([BX + bcols.min() - 10, G - 12, BX + bcols.max() + 10, G + 12], fill=int(110 * max(0.35, 1 - BLIFT / 400)))
sh2 = sh2.filter(ImageFilter.GaussianBlur(9)); s2 = Image.new("RGBA", (W, H), (20, 20, 30, 255)); s2.putalpha(sh2); cv.alpha_composite(s2)
cv.alpha_composite(B, (BX, BY)); cv.alpha_composite(M, (MX, MY))
ca = np.asarray(cv).copy(); op = ca[..., 3] > 6; lab, n = ndimage.label(op); sz = ndimage.sum(op, lab, range(1, n + 1)); ca[np.isin(lab, 1 + np.nonzero(sz < 400)[0]), 3] = 0
cv = Image.fromarray(ca); bb = cv.getbbox(); cv = cv.crop((max(0, bb[0] - 24), max(0, bb[1] - 24), min(W, bb[2] + 24), min(H, bb[3] + 24))); cv.save(OUT)
mr = MX + max(np.nonzero(am[y])[0].max() for y in range(300, fm) if am[y].any()); bl = BX + min(np.nonzero(ab[y])[0].min() for y in range(450, fb) if ab[y].any())
print(OUT, cv.size, "body gap", bl - mr)
