"""Crimson top views (the edit never gave a real high angle for crimson): recolour approved white top views by code. The white and crimson
fronts are pixel-aligned recolours of one mask, so the colour mapping is learned from them: surface luminance -> crimson RGB (median per
luminance bin). Gold crack, eye holes/blue glow and mouth line (dark) are left untouched. Args: src_png out_png"""
import sys
import numpy as np
from scipy import ndimage
from PIL import Image
A = "/media/cctsai/ai-data-02/cctsai/myrealm/masks5/angles/src"
w = np.asarray(Image.open(f"{A}/mask_1_white.png").convert("RGBA")).astype(int); c = np.asarray(Image.open(f"{A}/mask_3_crimson.png").convert("RGBA")).astype(int)
def surface(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gold = (r > 130) & (g > 95) & (b < 120) & (r - b > 50) & (r - g < 75) & (g - b > 25)
    dark = a[..., :3].max(-1) < 70; blue = (b - r > 45) & (b > 120) & (g < 150)
    sat = a[..., :3].max(-1) - a[..., :3].min(-1)                       # white surface is low-saturation; crack/glow rims are not
    glow = (b - r > 90) & (b > 150); warm = (r - b > 20)                # eye glow core; gold and its rim are warm, the cool shadows are surface
    holes = ndimage.binary_dilation(ndimage.binary_fill_holes(ndimage.binary_closing((dark | glow) & (a[..., 3] > 200), iterations=6)), iterations=1)   # whole eye hole incl. glow ring
    return (a[..., 3] > 200) & ~gold & ~holes & ~warm
m = surface(w) & (c[..., 3] > 200) & (c[..., 0] - c[..., 1] > 60)           # surface pixels on both
lum = (0.299 * w[..., 0] + 0.587 * w[..., 1] + 0.114 * w[..., 2]).astype(int)
lut = np.zeros((256, 3)); have = np.zeros(256, bool)
for v in range(256):
    k = m & (lum == v)
    if k.sum() > 20: lut[v] = np.median(c[k][:, :3], 0); have[v] = True
idx = np.nonzero(have)[0]
for ch in range(3): lut[:, ch] = np.interp(np.arange(256), idx, lut[idx, ch])   # fill gaps
s = np.asarray(Image.open(sys.argv[1]).convert("RGBA")).astype(int); out = s.copy(); sm = surface(s)
sl = (0.299 * s[..., 0] + 0.587 * s[..., 1] + 0.114 * s[..., 2]).astype(int).clip(0, 255)
out[sm, :3] = lut[sl[sm]]
Image.fromarray(out.astype("uint8"), "RGBA").save(sys.argv[2]); print(sys.argv[2], "surface px", int(sm.sum()))
