"""Duel v12 w5: paste an expression-edited face crop back on the maid layer. Qwen may zoom, so the face-skin bounding box of the edit is fitted to
the original face-skin box (scale + offset), then only an ellipse over her face (inside the opaque head, so no background) is replaced.
Pure PIL/numpy. Args: maid_rgba face_crop_png out_png"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
BOX = (350, 495, 460, 615); FACE = (378, 512, 436, 606)                       # crop box; face ellipse on the layer (from the 100% grid)
def skin_bbox(rgb):
    a = np.asarray(rgb.convert("RGB")).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = (r > 215) & (g > 170) & (b > 150) & (r - b > 18) & (r - b < 80)
    m[:, : int(m.shape[1] * 0.25)] = False                                   # hair side
    ys, xs = np.nonzero(m); return xs.min(), ys.min(), xs.max(), ys.max()
maid = Image.open(sys.argv[1]).convert("RGBA"); bg = Image.new("RGBA", maid.size, "white"); bg.alpha_composite(maid)
orig = bg.convert("RGB").crop(BOX); ed = Image.open(sys.argv[2]).convert("RGB").resize(orig.size, Image.LANCZOS)
ox0, oy0, ox1, oy1 = skin_bbox(orig); ex0, ey0, ex1, ey1 = skin_bbox(ed)
s = ((oy1 - oy0) / max(1, ey1 - ey0) + (ox1 - ox0) / max(1, ex1 - ex0)) / 2
big = ed.resize((round(ed.width * s), round(ed.height * s)), Image.LANCZOS)
dx, dy = BOX[0] + ox0 - round(ex0 * s), BOX[1] + oy0 - round(ey0 * s)
print("scale", round(s, 3), "offset", dx, dy)
layer = Image.new("RGB", maid.size, "white"); layer.paste(big, (dx, dy))
m = Image.new("L", maid.size, 0); ImageDraw.Draw(m).ellipse(FACE, fill=255); m = m.filter(ImageFilter.GaussianBlur(3))
out = maid.copy(); rgb = Image.composite(layer, maid.convert("RGB"), m); out = rgb.convert("RGBA"); out.putalpha(maid.getchannel("A")); out.save(sys.argv[3])
