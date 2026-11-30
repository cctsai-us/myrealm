"""Duel v12_04: like v2 but on the tall canvas from v12_place4.py; geometry from geom4.json (args: maid4 bandit4 out geom4.json); draws the lower shaft from his fist to the tsuba too.
Old: Duel v12 w5 v2 (v12_03): clear X - pole crosses the jitte rod ~70 px up its 130 px length, bigger side hook; also writes <out>_wmask.png (weapon pixels only).
Duel v12 w5: draw the two weapons by hand (models keep turning the jitte into a sword and the naginata blade into a scythe).
Jitte (identity_lock): short round iron rod, red wrapped grip, ONE side hook prong near the grip, no blade, no guard. Naginata: gently curved
single-edged blade on the bandit's pole, edge facing down, tip rising slightly. Shaded cylinder/steel, drawn at 4x then downsampled.
Layer order: bandit < naginata blade < jitte < maid (her fist wraps the grip). Pure PIL/numpy. Args: maid_rgba bandit_rgba out_png  (bandit layer shifted by BSHIFT so the shaft lands on the jitte)"""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import json
GEO = json.load(open(sys.argv[4])); TOP = GEO['TOP']
S = 4; W0, H0 = 1216, 1152 + TOP
def V(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def poly_layer(pts, fill, outline=None, ow=0):
    im = Image.new("RGBA", (W0 * S, H0 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    P = [(x * S, y * S) for x, y in pts]; d.polygon(P, fill=fill)
    if outline: d.line(P + [P[0]], fill=outline, width=int(ow * S), joint="curve")
    return im
def rod_layer(a, b, w, base, hi, dark):
    """shaded cylinder from a to b, width w: dark rim, base body, light stripe"""
    im = Image.new("RGBA", (W0 * S, H0 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy); nx, ny = -dy / L, dx / L
    def band(off0, off1, col):
        q = [(a[0] + nx * off0, a[1] + ny * off0), (b[0] + nx * off0, b[1] + ny * off0), (b[0] + nx * off1, b[1] + ny * off1), (a[0] + nx * off1, a[1] + ny * off1)]
        d.polygon([(x * S, y * S) for x, y in q], fill=col)
    band(-w / 2, w / 2, dark); band(-w / 2 + 1.0, w / 2 - 1.0, base); band(-w * 0.28, -w * 0.05, hi)
    for p in (a, b): d.ellipse([(p[0] - w / 2) * S, (p[1] - w / 2) * S, (p[0] + w / 2) * S, (p[1] + w / 2) * S], fill=dark)
    d.ellipse([(b[0] - w / 2 + 1) * S, (b[1] - w / 2 + 1) * S, (b[0] + w / 2 - 1) * S, (b[1] + w / 2 - 1) * S], fill=base)
    return im
def down(im): return im.resize((W0, H0), Image.LANCZOS)
maid, bandit = Image.open(sys.argv[1]).convert("RGBA"), Image.open(sys.argv[2]).convert("RGBA")
ma = np.array(maid); rr, gg, bb2 = ma[..., 0].astype(int), ma[..., 1].astype(int), ma[..., 2].astype(int)
yy0, xx0 = np.mgrid[0:H0, 0:W0]; yy0 = yy0 - TOP; fist0 = (xx0 - 499) ** 2 + (yy0 - 424) ** 2 < 18 ** 2
smear = (xx0 > 465) & (xx0 < 540) & (yy0 > 380) & (yy0 < 413) & ~fist0          # old pre-painted grip above her fist
ma[smear, 3] = 0
lum0 = (rr + gg + bb2) / 3
ghost = (xx0 >= 290) & (xx0 < 321) & (yy0 >= 557) & (yy0 < 589) & (lum0 < 130)                                               # RMBG ghost by the headband knot
ma[ghost, 3] = 0
maid = Image.fromarray(ma, "RGBA")
out = None

# --- naginata blade: base at the bandit's tsuba, along the pole direction, gentle sori (tip rises), edge on the lower side
C, Hh, Sv = GEO["C"], GEO["H"], GEO["S"]
base = (C[0] - Sv[0] * 30, C[1] - Sv[1] * 30); d = (-Sv[0], -Sv[1]); up = (-abs(Sv[1]), -abs(Sv[0])); Lb = 140
out = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
out.alpha_composite(down(rod_layer(Hh, base, 11, (40, 30, 26, 255), (120, 100, 85, 255), (12, 9, 8, 255))))       # lacquered lower shaft, under his fist
out.alpha_composite(bandit)
spine, edge = [], []
for i in range(0, 41):
    t = i / 40; c = (base[0] + d[0] * Lb * t + up[0] * 16 * t * t, base[1] + d[1] * Lb * t + up[1] * 16 * t * t)
    w = 13 * (1 - t) ** 0.55 + 0.6
    spine.append((c[0] + up[0] * w * 0.35, c[1] + up[1] * w * 0.35)); edge.append((c[0] - up[0] * w * 0.65, c[1] - up[1] * w * 0.65))
blade = poly_layer(spine + edge[::-1], (150, 158, 170, 255), (35, 38, 45, 255), 1.4)
shine = poly_layer([V(s, e, 0.55) for s, e in zip(spine, edge)][:36] + edge[:36][::-1], (228, 233, 240, 255))   # bright edge band
hamon = Image.new("RGBA", (W0 * S, H0 * S), (0, 0, 0, 0)); ImageDraw.Draw(hamon).line([(x * S, y * S) for x, y in [V(s, e, 0.5) for s, e in zip(spine, edge)][:36]], fill=(205, 212, 222, 255), width=2 * S)
habaki = poly_layer([(base[0] + up[0] * 6, base[1] + up[1] * 6), (base[0] + up[0] * 6 + d[0] * 8, base[1] + up[1] * 6 + d[1] * 8),
                     (base[0] - up[0] * 9 + d[0] * 8, base[1] - up[1] * 9 + d[1] * 8), (base[0] - up[0] * 9, base[1] - up[1] * 9)], (196, 160, 70, 255), (90, 70, 25, 255), 1.0)
for L_ in (blade, shine, hamon, habaki): out.alpha_composite(down(L_))
# --- jitte: grip axis from the AnyPose fist (top 522,445 -> bottom 538,522), rod continues up 100 px, side prong near the grip top
gt = (478.0, 411.0 + TOP); ux, uy = -0.902, -0.431; gb = (gt[0] - ux * 48, gt[1] - uy * 48)   # grip runs through her fist (frame 542,264 -> 600,292)
tip = (gt[0] + ux * 130, gt[1] + uy * 130); px, py = uy, -ux                       # px,py = side normal (toward the naginata blade)
J = Image.new("RGBA", (W0, H0), (0, 0, 0, 0)); G = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))   # G = grip parts redrawn over her hand except fingers
J.alpha_composite(down(rod_layer(gt, tip, 10, (70, 74, 84, 255), (165, 172, 184, 255), (18, 19, 24, 255))))              # round iron rod
J.alpha_composite(down(rod_layer(gb, gt, 11, (165, 28, 34, 255), (215, 80, 80, 255), (60, 10, 12, 255))))               # red wrapped grip
G.alpha_composite(down(rod_layer(gb, gt, 11, (165, 28, 34, 255), (215, 80, 80, 255), (60, 10, 12, 255))))               # red wrapped grip
wrap = Image.new("RGBA", (W0 * S, H0 * S), (0, 0, 0, 0)); dw = ImageDraw.Draw(wrap)
for k in range(1, 9):                                                                                                     # diamond wrap lines
    c = V(gb, gt, k / 9); dw.line([((c[0] - px * 5) * S, (c[1] - py * 5) * S), ((c[0] + px * 5 + ux * 4) * S, (c[1] + py * 5 + uy * 4) * S)], fill=(95, 15, 18, 255), width=S)
J.alpha_composite(down(wrap))
G.alpha_composite(down(wrap))
J.alpha_composite(down(rod_layer((gt[0] - ux * 2, gt[1] - uy * 2), (gt[0] + ux * 5, gt[1] + uy * 5), 12, (176, 140, 60, 255), (230, 200, 120, 255), (70, 52, 20, 255))))  # brass collar
G.alpha_composite(down(rod_layer((gt[0] - ux * 2, gt[1] - uy * 2), (gt[0] + ux * 5, gt[1] + uy * 5), 12, (176, 140, 60, 255), (230, 200, 120, 255), (70, 52, 20, 255))))  # brass collar
J.alpha_composite(down(rod_layer((gb[0] + ux * 1, gb[1] + uy * 1), (gb[0] - ux * 6, gb[1] - uy * 6), 9, (70, 74, 84, 255), (165, 172, 184, 255), (18, 19, 24, 255))))   # iron pommel cap
G.alpha_composite(down(rod_layer((gb[0] + ux * 1, gb[1] + uy * 1), (gb[0] - ux * 6, gb[1] - uy * 6), 9, (70, 74, 84, 255), (165, 172, 184, 255), (18, 19, 24, 255))))   # iron pommel cap
pb = (gt[0] + ux * 8 + px * 3, gt[1] + uy * 8 + py * 3); pk = (pb[0] + px * 13, pb[1] + py * 13); pt = (pk[0] + ux * 42, pk[1] + uy * 42)
J.alpha_composite(down(rod_layer(pb, pk, 7, (70, 74, 84, 255), (150, 156, 168, 255), (18, 19, 24, 255))))               # prong arm
J.alpha_composite(down(rod_layer(pk, pt, 7, (70, 74, 84, 255), (150, 156, 168, 255), (18, 19, 24, 255))))               # side hook prong, parallel to the rod
out.alpha_composite(J); out.alpha_composite(maid)                                                                          # her fist over the grip
mk = np.asarray(maid).astype(np.int32); r, g, b, al = mk[..., 0], mk[..., 1], mk[..., 2], mk[..., 3]
yy, xx = np.mgrid[0:H0, 0:W0]; fingers = (al > 128) & ((xx - 499) ** 2 + (yy - 424 - TOP) ** 2 < 18 ** 2)                       # her fist stays on top of the grip
ga = np.asarray(G).copy(); ga[..., 3] = np.where(fingers, 0, ga[..., 3]); out.alpha_composite(Image.fromarray(ga, "RGBA"))
out.save(sys.argv[3])
wm = Image.new("RGBA", (W0, H0), (0, 0, 0, 0)); [wm.alpha_composite(down(L_)) for L_ in (blade, shine, hamon, habaki)]; wm.alpha_composite(J)
wa = np.asarray(wm)[..., 3].copy(); ga2 = np.asarray(Image.fromarray(ga, "RGBA"))[..., 3]; wa = np.maximum(wa, ga2); wa[np.asarray(maid)[..., 3] > 128] = np.where(ga2 > 0, ga2, 0)[np.asarray(maid)[..., 3] > 128]
Image.fromarray(wa, "L").save(sys.argv[3].replace(".png", "_wmask.png"))   # weapon pixels only (her fist excluded)
ja = np.maximum(np.asarray(J)[..., 3], ga2); ja = np.where(np.asarray(maid)[..., 3] > 128, ga2, ja)
Image.fromarray(ja.astype(np.uint8), "L").save(sys.argv[3].replace(".png", "_jmask.png"))   # jitte pixels only
