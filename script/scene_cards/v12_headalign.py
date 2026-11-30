"""Duel v12 w5: Qwen-Edit head crops come back zoomed/shifted. Find scale+offset that best matches the original head crop (grayscale, brute force),
then paste the aligned edit back with a feathered mask. Pure PIL/numpy, no GPU. Args: composite_rgba maid_edit bandit_edit out_png"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
BOX = {"maid": (210, 450, 470, 710), "bandit": (740, 100, 1000, 360)}
def g(im): return np.asarray(im.convert("L"), dtype=np.float32)
def align(base, ed, box):
    n = box[2] - box[0]; orig = base.crop(box); o = g(orig.resize((n // 2, n // 2)))
    best = (1e9, None)
    for s in np.arange(0.5, 1.06, 0.02):
        m = int(n * s); e = ed.resize((m, m), Image.LANCZOS)
        for dx in range(-n // 2 + m // 2 - 30, n // 2 - m // 2 + 31, 4):
            for dy in range(-n // 2 + m // 2 - 30, n // 2 - m // 2 + 31, 4):
                c = Image.new("RGB", (n, n), "white"); c.paste(e, (n // 2 - m // 2 + dx, n // 2 - m // 2 + dy))
                d = np.abs(g(c.resize((n // 2, n // 2))) - o)[n // 8: -n // 8, n // 8: -n // 8].mean()
                if d < best[0]: best = (d, (m, n // 2 - m // 2 + dx, n // 2 - m // 2 + dy))
    return best
base = Image.open(sys.argv[1]).convert("RGBA"); bg = Image.new("RGBA", base.size, "white"); bg.alpha_composite(base); base = bg.convert("RGB")
out = base.copy()
for who, p in [(w, q) for w, q in (("maid", sys.argv[2]), ("bandit", sys.argv[3])) if q != "-"]:
    box = BOX[who]; n = box[2] - box[0]; ed = Image.open(p).convert("RGB")
    d, (m, x, y) = align(base, ed, box); print(who, "diff", round(float(d), 1), "scale", m / n, "at", x, y)
    big = ed.resize((m, m), Image.LANCZOS); mask = Image.new("L", (m, m), 0); r = max(8, m // 10)
    ImageDraw.Draw(mask).ellipse([r, r, m - r, m - r], fill=255); mask = mask.filter(ImageFilter.GaussianBlur(r / 2))
    out.paste(big, (box[0] + x, box[1] + y), mask)
out.save(sys.argv[4])
