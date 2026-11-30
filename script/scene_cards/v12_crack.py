"""Duel v12_05: draw the approved thin gold crack from the mask top down to the right eye slit (joins the existing crack below the eye).
Drawn at 4x and downsampled; only painted where the mask is (alpha kept). Pure PIL. Args: in_rgba out_rgba"""
import sys
from PIL import Image, ImageDraw
im = Image.open(sys.argv[1]).convert("RGBA"); S = 4
pts = [(854.0, 114.8), (855.4, 117.8), (854.1, 121.0), (855.1, 124.2), (854.8, 126.5)]      # mask top -> right eye slit (100% grid)
L = Image.new("RGBA", (im.width * S, im.height * S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
P = [(x * S, y * S) for x, y in pts]
d.line(P, fill=(120, 90, 30, 200), width=int(1.8 * S), joint="curve")                        # darker edge
d.line(P, fill=(214, 176, 72, 255), width=int(1.0 * S), joint="curve")                       # gold core
d.line([(x + 1, y) for x, y in P[1:3]], fill=(120, 90, 30, 180), width=int(0.6 * S))           # tiny side branch shading
L = L.resize(im.size, Image.LANCZOS)
out = im.copy(); out.alpha_composite(L)
a0 = im.getchannel("A"); out.putalpha(a0); out.save(sys.argv[2])
