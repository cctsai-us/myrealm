"""Face area of an unmasked full-body picture: skin-coloured pixels in the top of the picture, the largest blob's box,
cut at the chin (box height <= 1.35 x width), drawn as a filled ellipse. White = repaint (the mask goes there). Args: in.png out_mask.png"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
im = Image.open(sys.argv[1]).convert("RGB"); W, H = im.size
hsv = np.asarray(im.convert("HSV")).astype(int); h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
skin = (h < 30) & (s > 35) & (s < 190) & (v > 90)                    # warm skin tones, fair to tan
skin[int(H * 0.30):] = False                                         # the face is in the top 30 %
m = Image.fromarray((skin * 255).astype("uint8")).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(9))
a = np.asarray(m) > 0; ys, xs = np.nonzero(a)
cx = int(np.median(xs)); top = ys.min()                              # face column, forehead/top of skin
row = a[:, max(cx - 120, 0):cx + 120]
w = max((r.sum() for r in row[top:top + 200]), default=0)            # widest skin row near the top = face width
x0, x1 = cx - w // 2 - 6, cx + w // 2 + 6; y1 = top + int(1.3 * (x1 - x0))   # down to the chin
mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).ellipse((x0, top - 4, x1, y1), fill=255)
mask.filter(ImageFilter.GaussianBlur(3)).convert("RGB").save(sys.argv[2]); print("face box", x0, top, x1, y1)
