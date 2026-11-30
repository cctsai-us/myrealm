"""Duel v12_06: bring the low-denoise 2.5D pass back onto the weapon pixels only (jitte rod + red grip, naginata blade, lacquer pole).
Mask follows the drawn weapon shapes (w7/pre4_wmask + the pole band from v12_pole_lacquer geometry), eroded inside the opaque weapon pixels, then feathered.
Shape guards: the jitte hook prong + brass collar keep their pre pixels (the pass reshapes them); any pixel whose colour moved more than a shading
change (gate on per-channel diff) keeps its pre pixel. Alpha is never changed; RGB outside the mask stays bit-identical.
Pure PIL/numpy. Args: pre_rgba post_rgba wmask jmask out_png"""
import json, math, sys
import numpy as np
from PIL import Image, ImageFilter
pre_im = Image.open(sys.argv[1]).convert("RGBA"); post_im = Image.open(sys.argv[2]).convert("RGBA")
if post_im.size != pre_im.size: post_im = post_im.resize(pre_im.size, Image.LANCZOS)          # the pass rounds sizes to multiples of 16
pre = np.asarray(pre_im).astype(np.float32); post = np.asarray(post_im).astype(np.float32)
Hh, Wd = pre.shape[:2]; yy, xx = np.mgrid[0:Hh, 0:Wd]
GEO = json.load(open("/media/cctsai/ai-data-02/cctsai/myrealm/duel_v12/w7/geom4.json"))
wm = np.asarray(Image.open(sys.argv[3]).convert("L")) > 128; jm = np.asarray(Image.open(sys.argv[4]).convert("L")) > 128
# pole band (same geometry as v12_pole_lacquer.py)
H = np.array([696., 363.]); S = np.array([0.770, -0.638]); N = np.array([0.638, 0.770]); P = np.stack([xx - H[0], yy - H[1]], -1)
t = P @ S; dn = P @ N; c = np.where(t < 20, -2.0, -7.3 + 0.007 * t); u = (dn - c) / np.where(t < 20, 6.0, 6.5)
r, g, b = pre[..., 0], pre[..., 1], pre[..., 2]; lum = (r + g + b) / 3
skin = (r > 150) & (r - g > 32) & (g - b < r - g) & (r - b > 45)
pole = (np.abs(u) <= 1.3) & (t > -352) & (t < 505) & (lum < 110) & ~skin & ~(jm) & ~(b > r + 12)                   # blue kosode next to the pole is not pole
# hook prong + brass collar: keep pre (geometry from v12_drawweapons4.py)
gt = GEO["gt"]; ux, uy = GEO["r"]; px, py = uy, -ux
pb = (gt[0] + ux * 8 + px * 3, gt[1] + uy * 8 + py * 3); pk = (pb[0] + px * 13, pb[1] + py * 13); pt = (pk[0] + ux * 42, pk[1] + uy * 42)
def segd(a, b_):
    ax, ay = a; bx, by = b_; vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy
    s = np.clip(((xx - ax) * vx + (yy - ay) * vy) / L2, 0, 1); return np.hypot(xx - ax - s * vx, yy - ay - s * vy)
keep = (segd(pb, pk) < 7) | (segd(pk, pt) < 7) | (segd((gt[0] - ux * 4, gt[1] - uy * 4), (gt[0] + ux * 7, gt[1] + uy * 7)) < 10)
from PIL import ImageDraw                                                                    # the whole hook loop (rod, prong and the pole seen through it)
lp = Image.new("L", (Wd, Hh), 0); rt = (gt[0] + ux * 50, gt[1] + uy * 50)
ImageDraw.Draw(lp).polygon([(gt[0] - ux * 4, gt[1] - uy * 4), (pb[0] - ux * 4, pb[1] - uy * 4), pk, pt, rt], fill=255)
keep |= np.asarray(lp.filter(ImageFilter.MaxFilter(9))) > 0
A = np.array([[ux, -S[0]], [uy, -S[1]]]); q0 = H + N * -7.3 - np.array(gt); ss = np.linalg.solve(A, q0)          # rod line x pole centre line
X = np.array(gt) + ss[0] * np.array([ux, uy]); keep |= np.hypot(xx - X[0], yy - X[1]) < 14                       # crossing point: keep pre
opaque = pre[..., 3] >= 250
area = (wm | pole) & opaque; wpx = area.copy()                                               # wpx: weapon pixels only; nothing outside them may change
area = np.asarray(Image.fromarray((area * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 128      # 1 px inside the weapon edge: no white halo
area &= ~keep
d = np.abs(post[..., :3] - pre[..., :3]).max(-1)
gate = np.clip(1 - (d - 45) / 40, 0, 1)
bl = wm & ~jm; gate[bl] = np.clip(1 - (d[bl] - 80) / 50, 0, 1)                                 # blade: steel tone may move more (its outline is fixed by the mask)
gate = np.asarray(Image.fromarray((gate * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255                                                     # shading moves pass; colour/shape jumps keep pre
M = area.astype(np.float32) * gate
M = np.asarray(Image.fromarray((M * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
M *= wpx                                                                                     # feather stays inside the weapon pixels: hands, sleeves, faces untouched
o = pre.copy(); o[..., :3] = pre[..., :3] * (1 - M[..., None]) + post[..., :3] * M[..., None]
out = np.clip(np.round(o), 0, 255).astype(np.uint8); out[..., 3] = np.asarray(pre_im)[..., 3]
out[M == 0] = np.asarray(pre_im)[M == 0]
Image.fromarray(out, "RGBA").save(sys.argv[5])
Image.fromarray((M * 255).astype(np.uint8), "L").save(sys.argv[5].replace(".png", "_blendmask.png"))
print("crossing", X.round(1), "changed px", int((np.abs(out.astype(int) - np.asarray(pre_im).astype(int)).max(-1) > 0).sum()), "area", int(area.sum()), "pole", int(pole.sum()))
