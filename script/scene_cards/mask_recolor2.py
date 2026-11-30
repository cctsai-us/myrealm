"""Recolour a plain-mask view between the pixel-aligned fronts (white/gray/crimson): surface luminance -> target RGB learned from the two fronts; crack, eye holes + glow, mouth line untouched. Args: src_png out_png src_front tgt_front"""
import sys
def small(m, maxpx=20000):   # keep only eye/mouth-sized regions (a dark rim along the top edge must not fill half the face)
    from scipy import ndimage as nd
    lab, n = nd.label(m); sz = nd.sum(m, lab, range(1, n + 1)) if n else []
    return np.isin(lab, [i + 1 for i, v in enumerate(sz) if v <= maxpx])
import numpy as np
from scipy import ndimage
from PIL import Image
A = "/media/cctsai/ai-data-02/cctsai/myrealm/masks5/angles/src"
w = np.asarray(Image.open(f"{A}/{sys.argv[3]}").convert("RGBA")).astype(int); c = np.asarray(Image.open(f"{A}/{sys.argv[4]}").convert("RGBA")).astype(int)   # source front, target front (pixel-aligned recolours)
def surface(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gold = (r > 130) & (g > 95) & (b < 120) & (r - b > 50) & (r - g < 75) & (g - b > 25)
    dark = a[..., :3].max(-1) < 70; blue = (b - r > 45) & (b > 120) & (g < 150)
    sat = a[..., :3].max(-1) - a[..., :3].min(-1)                       # white surface is low-saturation; crack/glow rims are not
    glow = (b - r > 90) & (b > 150); warm = (r - b > 20)                # eye glow core; gold and its rim are warm, the cool shadows are surface
    holes = ndimage.binary_dilation(small(ndimage.binary_fill_holes(ndimage.binary_closing((dark | glow) & (a[..., 3] > 200), iterations=6))), iterations=1)   # whole eye hole incl. glow ring
    return (a[..., 3] > 200) & ~gold & ~holes & ~warm
def plain(a):   # target side: everything but crack, eye holes/glow, mouth line (a crimson surface is warm, so no warm test here)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gold = (r > 130) & (g > 95) & (b < 120) & (r - b > 50) & (r - g < 75) & (g - b > 25) & (np.abs(r - g) < 60)
    dark = a[..., :3].max(-1) < 70; glow = (b - r > 90) & (b > 150)
    holes = ndimage.binary_dilation(small(ndimage.binary_fill_holes(ndimage.binary_closing((dark | glow) & (a[..., 3] > 200), iterations=6))), iterations=2)
    return (a[..., 3] > 200) & ~ndimage.binary_dilation(gold, iterations=2) & ~holes
m = surface(w) & plain(c)                                    # surface pixels on both fronts
lum = (0.299 * w[..., 0] + 0.587 * w[..., 1] + 0.114 * w[..., 2]).astype(int)
lut = np.zeros((256, 3)); have = np.zeros(256, bool)
for v in range(256):
    k = m & (lum == v)
    if k.sum() > 20: lut[v] = np.median(c[k][:, :3], 0); have[v] = True
idx = np.nonzero(have)[0]
for ch in range(3): lut[:, ch] = np.interp(np.arange(256), idx, lut[idx, ch])   # fill gaps
for ch in range(3): lut[:, ch] = np.convolve(np.pad(lut[:, ch], 7, mode='edge'), np.ones(15) / 15, mode='valid')   # smooth: no blotches between bins
s = np.asarray(Image.open(sys.argv[1]).convert("RGBA")).astype(int); out = s.copy(); sm = surface(s)
sl = (0.299 * s[..., 0] + 0.587 * s[..., 1] + 0.114 * s[..., 2]).astype(int).clip(0, 255)
out[sm, :3] = lut[sl[sm]]
Image.fromarray(out.astype("uint8"), "RGBA").save(sys.argv[2]); print(sys.argv[2], "surface px", int(sm.sum()))
