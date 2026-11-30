"""v3: restore all original sky except where the new image has castle walls, dark roofs, banners or crests (v2 left blotchy haze).
v2: restore only where the new pixel is a bluish darker mountain/haze over original sky (v1 restored all original sky and chopped new roof tips).
Post-process v3 _kikyo outputs (no GPU): wherever the ORIGINAL p2 image is open sky, put the original sky back (removes the mountain the
edit painted in s1664032 and any sky tone step); also restore the outer 12 px columns (tile-edge stripe). Then _dk2 + 9:19.5 cuts.
Args: in_dir out_dir seed:orig_path ..."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None
IN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
def dk2(full):                                                                           # same lower darkening as sakamoto_shuttatsu.py
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_shuttatsu_02_{pos}_s{seed}{tag}.png")
for it in sys.argv[3:]:
    seed, orig = it.split(":", 1)
    o = np.asarray(Image.open(orig).convert("RGB"), np.float32); n = np.asarray(Image.open(IN / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo.png").convert("RGB"), np.float32)
    sky = (o[..., 2] - o[..., 0] > 35) & (o[..., 2] > 150)                               # original pixels that are blue sky
    sky[int(o.shape[0] * 0.62):] = False                                                 # only above the waterline (lake is blue too, untouched anyway)
    ln = n.mean(-1)
    keep = (n.min(-1) > 185) | ((ln < 140) & (n[..., 2] - n[..., 0] < 28))  # new white walls/banners, dark roofs
    keep = ndimage.binary_dilation(keep, iterations=3)                                   # plus their 3 px edges
    crest = (n[..., 2] - n[..., 0] > 30) & (n.min(-1) > 90) & ndimage.binary_dilation(n.min(-1) > 185, iterations=6)  # blue crests sitting on white cloth
    sky = ndimage.binary_opening(sky, iterations=2) & ~keep & ~ndimage.binary_dilation(crest, iterations=2)
    m = np.asarray(Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), np.float32)[..., None] / 255
    f = o * m + n * (1 - m)
    f[:, :12] = o[:, :12]; f[:, -12:] = o[:, -12:]                                         # tile-edge stripe -> original columns
    full = Image.fromarray(np.clip(f, 0, 255).astype(np.uint8))
    full.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo.png"); cut(full, seed, "_kikyo")
    d = dk2(full); d.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo_dk2.png"); cut(d, seed, "_kikyo_dk2"); print(seed, "ok", flush=True)
