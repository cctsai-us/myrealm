"""Duel v10: make the bandit mask's gold crack readable at full size (owner identity_lock: thin gold crack from the top through the right eye).
Redraws a gold line with a dark edge along the measured existing crack path (+ one short branch), 4x supersampled. Args: in_png out_png x,y x,y ..."""
import sys
from PIL import Image, ImageDraw
IM = Image.open(sys.argv[1]).convert("RGBA"); W, H = IM.size; pts = [tuple(float(v) for v in p.split(",")) for p in sys.argv[3:]]
S = 4; lay = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
P = [(x * S, y * S) for x, y in pts]
sh = [(x + 1.6 * S, y + 1.4 * S) for x, y in P]; d.line(sh, fill=(40, 40, 55, 120), width=int(3.4 * S), joint="curve")   # recessed shadow (depth)
d.line(P, fill=(90, 62, 18, 255), width=int(3.0 * S), joint="curve")              # dark edge
d.line(P, fill=(222, 178, 70, 255), width=int(1.7 * S), joint="curve")            # gold
hl = [(x - 0.5 * S, y - 0.5 * S) for x, y in P]; d.line(hl, fill=(255, 238, 170, 220), width=max(1, int(0.6 * S)), joint="curve")   # top-left highlight
mid = P[len(P) // 2]; br = [mid, (mid[0] - 8 * S, mid[1] + 5 * S), (mid[0] - 12 * S, mid[1] + 4 * S)]
d.line(br, fill=(90, 62, 18, 255), width=int(2.4 * S), joint="curve"); d.line(br, fill=(222, 178, 70, 255), width=int(1.2 * S), joint="curve")
lay = lay.resize((W, H), Image.LANCZOS); out = IM.copy(); out.alpha_composite(lay)
a = IM.split()[3]; out.putalpha(a); out.save(sys.argv[2]); print("crack ok", sys.argv[2])
