"""Duel v12_04b: make the thief's whole pole one material (black lacquer like the drawn lower shaft): recolour the pole band through and around his
hands with cylinder shading; fingers (skin), cloth and white trim keep their pixels; alpha unchanged. Then brighten the blue mask eye slits a bit.
Pure numpy. Args: in_rgba out_rgba jitte_mask_png"""
import sys
import numpy as np
from PIL import Image
a = np.array(Image.open(sys.argv[1]).convert("RGBA")).astype(np.float32)
H = np.array([696., 363.]); S = np.array([0.770, -0.638]); N = np.array([0.638, 0.770])
yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]; P = np.stack([xx - H[0], yy - H[1]], -1)
t = P @ S; dn = P @ N; c = np.where(t < 20, -2.0, -7.3 + 0.007 * t); u = (dn - c) / np.where(t < 20, 6.0, 6.5)                     # u in [-1,1] across the pole
r, g, b = a[..., 0], a[..., 1], a[..., 2]; mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
skin = (r > 150) & (r - g > 32) & (g - b < r - g) & (r - b > 45)                       # fingers stay on top
cloth = (b > r + 12) | ((mx - mn < 22) & ((r + g + b) / 3 > 185))                     # blue kosode, white trim
from PIL import ImageFilter
jm = np.asarray(Image.open(sys.argv[3]).convert("L").filter(ImageFilter.MaxFilter(7))) > 10      # never paint over the jitte
fist = (xx - 700) ** 2 + (yy - 345) ** 2 < 26 ** 2                                   # his lower fist: leave it alone
band = (np.abs(u) <= 1.25) & ~jm & ~fist & (t > -352) & (t < 505) & (a[..., 3] > 40) & ~skin & ~cloth
base, hi, rim = np.array([40, 30, 26.]), np.array([125, 104, 88.]), np.array([12, 9, 8.])
sh = np.exp(-((u + 0.35) / 0.22) ** 2)[..., None]; col = base + (hi - base) * sh
rimw = np.clip((np.abs(u) - 0.72) / 0.28, 0, 1)[..., None]; col = col * (1 - rimw) + rim * rimw
a[..., :3] = np.where(band[..., None], col, a[..., :3])
knob = (xx >= 680) & (xx <= 699) & (yy >= 346) & (yy <= 363) & (r - g < 20) & (g - b < 40) & ((r + g + b) / 3 > 185) & (a[..., 3] > 40)          # pale pole end-cap stub in his lower fist
knob2 = (xx >= 677) & (xx <= 702) & (yy >= 343) & (yy <= 368) & (g - b >= r - g - 5) & ((r + g + b) / 3 > 80) & (a[..., 3] > 40)
from scipy import ndimage
kb = (xx >= 676) & (xx <= 703) & (yy >= 342) & (yy <= 369)
skin_s = (r > 165) & (r - g > 35) & (r - b > 55)
km = ndimage.binary_dilation(knob | knob2, iterations=1) & kb & ~skin_s & (a[..., 3] > 40)
uk = (dn + 9.0) / 7.0                                                                     # the original pole axis runs through the cap here
ck = base + (hi - base) * np.exp(-((uk + 0.35) / 0.25) ** 2)[..., None]; ck = ck * 0.85      # end cap a bit darker than the shaft
a[..., :3] = np.where(km[..., None], ck, a[..., :3])
# mask eye slits: dark blue pixels inside the mask box -> brighter glowing blue
box = (xx > 815) & (xx < 869) & (yy >= 118) & (yy < 134)
slit = box & (b > r + 25) & ((r + g + b) / 3 < 140)
k = np.clip((140 - (r + g + b) / 3) / 100, 0, 1)[..., None]
a[..., :3] = np.where(slit[..., None], a[..., :3] * (1 - 0.7 * k) + np.array([90, 185, 255.]) * 0.7 * k, a[..., :3])
print("pole px", int(band.sum()), "slit px", int(slit.sum()))
Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(sys.argv[2])
