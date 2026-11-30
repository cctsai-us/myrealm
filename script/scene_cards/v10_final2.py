"""Duel v10 composite #2 (coordinator 21:12): her jitte now points TOWARD the bandit, so his blade rests on the middle of the iron rod.
Old jitte erased from the maid (hand kept); layers: bandit (bottom) -> maid -> new jitte (red grip in her fist, ferrule, black rod ~200 px
to the right, small hook prong beside the grip, colours as her approved sprite) -> her fingers on top. Feet on one ground line, bodies GAP apart.
Bandit is shifted vertically by the min needed so his blade's lower edge touches the rod. Args: maid_rgb bandit_rgba out_png gap"""
import math, os, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
MRGB, BRGBA, FOUT, GAP = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]); sys.argv = ["chain", "bandit", str(FOUT.parent)]
exec(src.split("def save(im, name)")[0])
N = Image.open(MRGB).convert("RGB").resize((832, 1216)); n = np.asarray(N).astype(int); r, g, b = n[..., 0], n[..., 1], n[..., 2]
skin = (r > 170) & (g > 120) & (b > 90) & (r - b > 35) & (r - g > 12)
hand = np.zeros(skin.shape, bool); hand[95:215, 500:625] = skin[95:215, 500:625]
hand = ndimage.binary_opening(hand, iterations=1)
bgc = tuple(int(v) for v in np.median(n[20:60, 20:200].reshape(-1, 3), 0))
er = N.copy(); d = ImageDraw.Draw(er)
for bx in ((205, 92, 525, 175), (598, 110, 660, 215)): d.rectangle(bx, fill=bgc)        # rod + grip end + hook, left and right of the fist
ea = np.asarray(er).astype(int); redm = (ea[..., 0] > 80) & (ea[..., 0] > 1.6 * ea[..., 1]) & (ea[..., 0] > 1.6 * ea[..., 2]); redm[:, :480] = False; redm[230:] = False
gold = (ea[..., 0] > 140) & (ea[..., 1] > 95) & (ea[..., 2] < 100) & (ea[..., 0] - ea[..., 2] > 70); gold[:, :480] = False; gold[:, 680:] = False; gold[:95] = False; gold[240:] = False
redm |= gold
ea[redm] = bgc; er = Image.fromarray(ea.astype(np.uint8))                                 # red grip bits between her fingers
c = {"1": {"class_type": "LoadImage", "inputs": {"image": "v10g_m.png"}}, "30": RMBG("1"), "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "v10g"}}}
M = run("comfyui_image", c, None, {"v10g_m.png": b64(er)}).convert("RGBA").resize((832, 1216))
B = Image.open(BRGBA).convert("RGBA").resize((832, 1216))
def feet(im): a = np.asarray(im)[..., 3]; return int(np.nonzero(a.max(1) > 128)[0].max())
fm, fb = feet(M), feet(B); s = float(os.environ.get("SCALE", "1.044")); Bs = B.resize((round(832 * s), round(1216 * s)), Image.LANCZOS)
G, MX = 1300, 60
am = np.asarray(M)[..., 3] > 128; ab = np.asarray(Bs)[..., 3] > 128
mr = max(np.nonzero(am[y])[0].max() for y in range(420, 1150) if am[y].any())
bl = min(np.nonzero(ab[y])[0].min() for y in range(round(420 * s), round(1150 * s)) if ab[y].any())
BX = MX + mr + GAP - bl; MY = G - fm; BY = G - round(fb * s)
# jitte in canvas coords: grip axis through her fist
hy, hx = np.nonzero(hand); fx0, fx1 = hx.min() + MX, hx.max() + MX; fy = float(np.median(hy[hy < np.percentile(hy, 40)])) + MY
ang = math.radians(float(os.environ.get("ANG", "-4.0"))); ux, uy = math.cos(ang), math.sin(ang); nx, ny = -uy, ux
if ny > 0: nx, ny = -nx, -ny
gx0 = fx0 - 12; GL = (fx1 + 10) - gx0; FER, TH = 14, 17; ROD = int(os.environ.get("ROD", "120"))
if os.environ.get("TIP"):                                               # place by weapon: his blade tip just past her fist, on the rod
    wy = round(330 * s); tipx = min(np.nonzero(ab[y])[0].min() for y in range(0, wy) if ab[y].any())
    BX = round(gx0 + GL + FER + int(os.environ["TIP"]) - tipx)
    gap = BX + bl - (MX + mr); log("body gap", gap)
S = 4; Wc = max(BX + Bs.width, MX + 832, int(gx0 + GL + FER + ROD) + 40) + 20; Hc = G + 40
lay = Image.new("RGBA", (Wc * S, Hc * S), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
def band(a0, a1, o0, o1, col):
    pts = [(gx0 + ux * a + nx * o, fy + uy * a + ny * o) for a, o in ((a0, o0), (a1, o0), (a1, o1), (a0, o1))]
    dl.polygon([(x * S, y * S) for x, y in pts], fill=col)
h = TH / 2
band(0, GL, -h - 1, h + 1, (150, 22, 26, 255))                                       # red cord grip
for k in range(0, int(GL), 9): band(k, k + 3, -h - 1, h + 1, (95, 12, 16, 255))       # cord wraps
band(-6, 0, -h - 1.5, h + 1.5, (196, 150, 60, 255))                                   # brass pommel cap
band(GL, GL + FER, -h - 1.5, h + 1.5, (170, 174, 180, 255)); band(GL + 2, GL + FER - 2, h * 0.2, h + 1.5, (215, 218, 222, 255))   # ferrule
band(GL + FER, GL + FER + ROD, -h, h, (24, 27, 33, 255)); band(GL + FER + 4, GL + FER + ROD - 4, h * 0.15, h * 0.65, (88, 94, 104, 255))
band(GL + FER, GL + FER + ROD, -h, -h * 0.55, (12, 13, 16, 255))
tx, ty = gx0 + ux * (GL + FER + ROD), fy + uy * (GL + FER + ROD); dl.ellipse([(tx - h) * S, (ty - h) * S, (tx + h) * S, (ty + h) * S], fill=(24, 27, 33, 255))
band(GL + FER - 1, GL + FER + 7, -h - 9, -h + 2, (120, 124, 132, 255))              # hook stem down off the ferrule (lower side, away from the blade)
band(GL + FER + 3, GL + FER + 58, -h - 13, -h - 6, (120, 124, 132, 255))             # hook prong below the rod, parallel, 6 px gap, toward the tip
band(GL + FER + 5, GL + FER + 56, -h - 8, -h - 6, (205, 208, 214, 255))              # its highlight
lay = lay.resize((Wc, Hc), Image.LANCZOS)
# vertical: blade lower edge (alpha, x-range over the rod middle) should sit on the rod top edge
cv = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); cv.alpha_composite(Bs, (BX, BY))
la = np.asarray(lay)[..., 3] > 128; rx = int(gx0 + ux * (GL + FER + ROD * 0.55)); rodtop = int(np.nonzero(la[:, rx])[0].min())
ca = np.asarray(cv)[..., 3] > 128; col = np.nonzero(ca[:rodtop + 400, rx])[0]
bladebot = int(col[col < rodtop + 60].max()) if len(col[col < rodtop + 60]) else None
shift = 0   # keep both on the ground line; the rod is drawn over the blade where they meet
log("rod top", rodtop, "blade bottom", bladebot, "shift", shift)
cv = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); cv.alpha_composite(Bs, (BX, BY + shift)); cv.alpha_composite(M, (MX, MY)); cv.alpha_composite(lay)   # rod in front; his raised blade rests on it
hm = Image.new("L", (Wc, Hc), 0); hm.paste(Image.fromarray((hand * 255).astype(np.uint8)), (MX, MY))
handimg = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); handimg.paste(N.convert("RGBA"), (MX, MY)); cv.paste(handimg, (0, 0), hm.filter(ImageFilter.GaussianBlur(0.7)))
ca2 = np.asarray(cv).copy(); ci = ca2.astype(int)                    # stray gold/brass blob under the grip (old pommel cap) -> copy grip from the left
y0, y1, x0, x1 = int(fy - h - 6), int(fy + h + 18), int(gx0 + 12), int(gx0 + GL + FER)
sub = ci[y0:y1, x0:x1]; gm = (sub[..., 0] > 150) & (sub[..., 1] > 90) & (sub[..., 2] < 95) & (sub[..., 0] - sub[..., 2] > 80) & (sub[..., 3] > 100)
gm[:, :int(fx1 - x0 + 2)] = False                                       # never touch her fist
if 8 < gm.sum() < 400:
    gy, gx = np.nonzero(gm); bx0, bx1 = gx.min() + x0 - 3, gx.max() + x0 + 4
    ca2[y0:y1, bx0:bx1] = ca2[y0:y1, bx0 - (bx1 - bx0) - 2:bx0 - 2]; cv = Image.fromarray(ca2); log("gold blob fixed", int(gm.sum()))
ca3 = np.asarray(cv).copy(); op = ca3[..., 3] > 6; lab3, n3 = ndimage.label(op)   # drop small specks not connected to a figure
sz = ndimage.sum(op, lab3, range(1, n3 + 1)); small = np.isin(lab3, 1 + np.nonzero(sz < 400)[0]); ca3[small, 3] = 0; cv = Image.fromarray(ca3); log("specks removed", int(small.sum()))
bb = cv.getbbox(); cv = cv.crop((max(0, bb[0] - 24), max(0, bb[1] - 24), min(Wc, bb[2] + 24), min(Hc, bb[3] + 24))); cv.save(FOUT)
log("saved", FOUT.name, cv.size, "BX", BX, "shift", shift)
