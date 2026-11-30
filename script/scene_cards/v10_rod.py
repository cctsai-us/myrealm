"""Duel v10: AnyPose kept the maid's red grip + end hook but drew a sword blade + guard. Erase blade+guard and draw the approved jitte rod
(round black iron rod, light highlight along the top, rounded tip, silver ferrule ring at the grip; colours sampled from her approved sprite)
from TIP to GUARD; her hand stays on top. 4x supersampled. Args: in_png out_png tip_x tip_y guard_x guard_y erase_box thick"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
IN, OUT = sys.argv[1], sys.argv[2]; TX, TY, GX, GY = (float(v) for v in sys.argv[3:7]); EB = tuple(int(v) for v in sys.argv[7].split(",")); TH = float(sys.argv[8])
N = Image.open(IN).convert("RGB").resize((832, 1216)); n = np.asarray(N).astype(int)
r, g, b = n[..., 0], n[..., 1], n[..., 2]
skin = (r > 170) & (g > 120) & (b > 90) & (r - b > 35) & (r - g > 12)
bgc = tuple(int(v) for v in np.median(n[20:60, 20:200].reshape(-1, 3), 0))
import os
base = N.copy()
if os.environ.get("EBAND"):                                               # erase only a band along the old blade (keeps hair below it)
    v = [int(x) for x in os.environ["EBAND"].split(",")]; ImageDraw.Draw(base).line([(v[0], v[1]), (v[2], v[3])], fill=bgc, width=v[4])
else:
    ImageDraw.Draw(base).rectangle(EB, fill=bgc)
S = 4; W, H = 832 * S, 1216 * S
lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
L = math.hypot(GX - TX, GY - TY); ux, uy = (GX - TX) / L, (GY - TY) / L; nx, ny = -uy, ux        # along rod, normal (pointing up-ish)
if ny > 0: nx, ny = -nx, -ny
def band(off0, off1, a0, a1, col):                                     # quad from along a0..a1, normal offsets off0..off1 (in px)
    pts = [(TX + ux * a0 + nx * off0, TY + uy * a0 + ny * off0), (TX + ux * a1 + nx * off0, TY + uy * a1 + ny * off0),
           (TX + ux * a1 + nx * off1, TY + uy * a1 + ny * off1), (TX + ux * a0 + nx * off1, TY + uy * a0 + ny * off1)]
    d.polygon([(x * S, y * S) for x, y in pts], fill=col)
h = TH / 2; FER = 16
band(-h, h, h, L - FER, (24, 27, 33, 255))                             # rod body
band(h * 0.15, h * 0.65, h + 4, L - FER - 2, (88, 94, 104, 255))       # highlight stripe
band(-h, -h * 0.55, h, L - FER, (12, 13, 16, 255))                     # shadow edge
cx0, cy0 = TX + ux * h, TY + uy * h; d.ellipse([(cx0 - h) * S, (cy0 - h) * S, (cx0 + h) * S, (cy0 + h) * S], fill=(24, 27, 33, 255))   # rounded tip on the axis
band(-h - 1.5, h + 1.5, L - FER, L, (170, 174, 180, 255))              # ferrule ring
band(h * 0.2, h + 1.5, L - FER + 2, L - 2, (215, 218, 222, 255))
lay = lay.resize((832, 1216), Image.LANCZOS)
out = base.convert("RGBA"); out.alpha_composite(lay)
hand = np.zeros(skin.shape, bool); hand[EB[1]:EB[3] + 1, EB[0]:EB[2] + 1] = skin[EB[1]:EB[3] + 1, EB[0]:EB[2] + 1]; hand[:, :int(GX) + 3] = False
out = out.convert("RGB"); out.paste(N, (0, 0), Image.fromarray((hand * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)))
out.save(OUT); print(OUT, "len %.0f angle %.1f" % (L, math.degrees(math.atan2(GY - TY, GX - TX))))
