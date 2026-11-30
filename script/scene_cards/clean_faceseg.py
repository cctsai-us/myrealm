"""Automatic clean-up of a FaceSegment mask (no hand tuning): keep the largest blob (the face), fill holes, cut at the jaw
(rows narrower than 60 % of the widest face row below it), grow 4 px. Args: fseg.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
m = np.asarray(Image.open(sys.argv[1]).convert("L")) > 127
lab, n = ndimage.label(m); face = lab == (1 + int(np.argmax(ndimage.sum(m, lab, range(1, n + 1)))))
face = ndimage.binary_fill_holes(ndimage.binary_closing(face, iterations=3)); rows = face.sum(1); ys = np.nonzero(rows)[0]
peak = ys.min() + int(np.argmax(rows[ys.min():ys.max() + 1]))
cut = next((y for y in range(peak, ys.max() + 1) if rows[y] < 0.6 * rows[peak]), ys.max() + 1); face[cut:] = False
out = Image.fromarray((face * 255).astype("uint8")).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.5))
out.convert("RGB").save(sys.argv[2]); print(sys.argv[2], "rows", ys.min(), cut)
