"""Duel v12 w5: draw the approved blue-glowing slanted eye slit into the bandit mask. Dark pixels in the slit box are painted mask-white, then one
narrow slanted lens is drawn in cyan with a soft additive glow. Pure PIL/numpy. Args: in_png out_png x0 y0 x1 y1 (lens spans the box diagonal, low-left to high-right)"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
im = Image.open(sys.argv[1]); has_a = im.mode == "RGBA"; a = np.asarray(im.convert("RGBA")).astype(np.float32)
x0, y0, x1, y1 = map(int, sys.argv[3:7])
reg = a[y0:y1, x0:x1, :3]; dark = reg.mean(axis=2) < 170
white = np.median(a[y0 - 12:y0 - 4, x0:x1, :3].reshape(-1, 3), axis=0)  # mask white sampled just above the slit
reg[dark] = white; a[y0:y1, x0:x1, :3] = reg
def lens_mask(grow):
    m = Image.new("L", im.size, 0); d = ImageDraw.Draw(m); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pts = [(x0 + 1, y1 - 2), (x0 + (x1 - x0) * 0.42, y0 + (y1 - y0) * 0.42), (x1 - 1, y0 + 1), (x0 + (x1 - x0) * 0.55, y0 + (y1 - y0) * 0.72)]
    pts = [(cx + (px - cx) * grow, cy + (py - cy) * grow) for px, py in pts]; d.polygon(pts, fill=255); return m
def arr(m, r): return np.asarray(m.filter(ImageFilter.GaussianBlur(r)), np.float32)[..., None] / 255
O, C, G = arr(lens_mask(1.35), 0.7), arr(lens_mask(1.0), 0.6), arr(lens_mask(1.0), 5)
a[..., :3] = a[..., :3] * (1 - G * 0.55) + np.array([60, 170, 255], np.float32) * G * 0.55      # soft blue glow on the mask
a[..., :3] = a[..., :3] * (1 - O) + np.array([25, 85, 175], np.float32) * O                       # dark blue slit rim
a[..., :3] = a[..., :3] * (1 - C) + np.array([150, 235, 255], np.float32) * C                     # bright cyan core
out = Image.fromarray(a.astype(np.uint8), "RGBA"); (out if has_a else out.convert("RGB")).save(sys.argv[2])
