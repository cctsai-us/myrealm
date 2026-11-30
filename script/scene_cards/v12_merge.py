"""Duel v12 w5 v3: after the light whole-image 2.5D pass, bring back the pre-pass pixels where the pass mutated approved details: the jitte (its own
pixel mask, dilated 2 px, feathered) and the bandit's mask face (feathered ellipse). RGBA lerp incl. alpha, so no background is pasted.
Pure PIL/numpy. Args: post_rgba pre_rgba jmask_png out_png cx cy rx ry [cx cy rx ry ...] (more ellipses restored the same way)"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
pre_im = Image.open(sys.argv[2]).convert("RGBA"); post_im = Image.open(sys.argv[1]).convert("RGBA")
if post_im.size != pre_im.size: post_im = post_im.resize(pre_im.size, Image.LANCZOS)          # the pass rounds sizes to multiples of 16
post, pre = np.asarray(post_im, np.float32), np.asarray(pre_im, np.float32)
jm = Image.open(sys.argv[3]).convert("L").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
em = Image.new("L", jm.size, 0); dr = ImageDraw.Draw(em); vals = list(map(float, sys.argv[5:]))
for i in range(0, len(vals), 4):
    cx, cy, rx, ry = vals[i:i + 4]; dr.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
em = em.filter(ImageFilter.GaussianBlur(4))
M = np.maximum(np.asarray(jm, np.float32), np.asarray(em, np.float32))[..., None] / 255
pm, qm = post.copy(), pre.copy()
pm[..., :3] *= pm[..., 3:4] / 255; qm[..., :3] *= qm[..., 3:4] / 255                 # premultiplied lerp: transparent pixels add no colour
o = pm * (1 - M) + qm * M; a = o[..., 3:4]; o[..., :3] = np.where(a > 0, o[..., :3] * 255 / np.maximum(a, 1e-3), 0)
Image.fromarray(np.clip(o, 0, 255).astype(np.uint8), "RGBA").save(sys.argv[4])
