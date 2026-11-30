"""Exact face area from the unmasked picture: skin pixels of the face only (forehead below hair/headwear down to the chin, cheek
to cheek), neck cut off where the skin narrows below the jaw. Holes (eyes, brows, mouth) filled. Args: in.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
im = Image.open(sys.argv[1]).convert("RGB"); W, H = im.size
hsv = np.asarray(im.convert("HSV")).astype(int); h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
skin = (h < 30) & (s > 30) & (s < 200) & (v > 80); skin[int(H * 0.32):] = False
lab, n = ndimage.label(skin); sizes = ndimage.sum(skin, lab, range(1, n + 1))
top_blobs = [i + 1 for i in np.argsort(sizes)[::-1][:3]]
cy = [ndimage.center_of_mass(skin, lab, i)[0] for i in top_blobs]; face = lab == top_blobs[int(np.argmin(cy))] if False else lab == top_blobs[0]
face = ndimage.binary_fill_holes(ndimage.binary_closing(face, iterations=6))
rows = face.sum(1); ys = np.nonzero(rows)[0]; top = ys.min(); peak = top + int(np.argmax(rows[top:top + 150]))
chin = next((y for y in range(peak, ys.max()) if rows[y] < 0.62 * rows[peak]), ys.max())   # jaw -> neck
face[chin + 4:] = False
m = Image.fromarray((face * 255).astype("uint8")).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5))
m.convert("RGB").save(sys.argv[2]); print("top", top, "chin", chin, "width", rows[peak])
