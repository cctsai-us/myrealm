"""Owner 2026-11-26 "bandit 01's post masked hair still changed": keep everything from the unmasked picture except the mask.
Mask pixels = where the masked picture became mask-like (near-white, or the gold crack / blue glow) and differs from the
original, inside the head area; filled, slightly grown and feathered; then the masked picture is pasted onto the original
only there. Args: nomask.png masked.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
a = Image.open(sys.argv[1]).convert("RGBA"); b = Image.open(sys.argv[2]).convert("RGBA")
A = np.asarray(a).astype(int); Bv = np.asarray(b).astype(int)
h = A.shape[0]; head = np.zeros(A.shape[:2], bool); head[: int(h * 0.32)] = True          # mask can only be on the head
diff = np.abs(A[..., :3] - Bv[..., :3]).sum(-1) > 60                                         # changed by the edit
r, g, bl = Bv[..., 0], Bv[..., 1], Bv[..., 2]
white = (r > 200) & (g > 200) & (bl > 200)                                                   # mask surface
shade = (abs(r - g) < 25) & (abs(g - bl) < 30) & (r > 120)                                   # mask's grey facets
gold = (r > 170) & (g > 130) & (bl < 110); blue = (bl > 170) & (r < 120)                     # crack, glow
m = head & diff & (white | shade | gold | blue)
mi = Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(5))   # close holes
bbox = mi.getbbox(); fill = Image.new("L", a.size, 0)
if bbox:                                                                                      # solid face region: ellipse in the bbox
    from PIL import ImageDraw
    ImageDraw.Draw(fill).ellipse(bbox, fill=255)
    mi = Image.fromarray(np.maximum(np.asarray(mi), np.asarray(fill) * (np.asarray(mi.filter(ImageFilter.MaxFilter(31))) > 0)).astype("uint8"))
mi = mi.filter(ImageFilter.GaussianBlur(2))
out = Image.composite(b, a, mi); out.save(sys.argv[3]); print("bbox", bbox)
