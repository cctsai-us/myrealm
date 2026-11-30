"""Re-composite sakamoto_shuttatsu p2 _kikyo without GPU: the band blend in shuttatsu_kikyo.py ghosted the castle in the tile overlap.
Take ONLY the crest pixels from the saved 2.5D tiles (bluish now, whitish banner cloth before), dilate + feather, paste onto the untouched original.
Args: out_dir seed:path:y0:y1 ... (same as shuttatsu_kikyo.py; reads kikyo_anima_s{seed}1/2.png from out_dir)"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None
OUT = Path(sys.argv[1])
def dk2(full):                                                                           # same lower darkening as sakamoto_shuttatsu.py
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, seed, tag):                                                                # 9:19.5 left/center/right -> 1290x2796
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_shuttatsu_02_{pos}_s{seed}{tag}.png")
for it in sys.argv[2:]:
    seed, path, y0, y1 = it.split(":"); seed, y0, y1 = int(seed), int(y0), int(y1)
    full = Image.open(path).convert("RGB"); W, H = full.size; bh = y1 - y0; half = (W + 160) // 2
    old = np.asarray(full, np.float32)[y0:y1]; out = old.copy()
    for k, x0 in ((1, 0), (2, W - half)):                                                # left tile, right tile
        new = np.asarray(Image.open(OUT / f"kikyo_anima_s{seed * 10 + k}.png").convert("RGB"), np.float32)
        o = old[:, x0:x0 + half]
        osat = o.max(-1) - o.min(-1)
        crest = (new[..., 2] - new[..., 0] > 20) & (new.max(-1) - new.min(-1) > 35) & ((o[..., 2] - o[..., 0] < 12) | (osat < 25))  # bluish now, not blue (sky) before
        crest = ndimage.binary_opening(crest, iterations=1)                              # drop single-pixel noise
        lab, n = ndimage.label(crest); keep = np.zeros(n + 1, bool)
        for i, sl in enumerate(ndimage.find_objects(lab), 1):                            # crest-shaped blobs: compact, about 15-50 px
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start; sz = (lab[sl] == i).sum()
            keep[i] = 12 <= h <= 55 and 12 <= w <= 55 and 0.5 <= h / w <= 2 and sz >= 0.35 * h * w and sz >= 100
        crest = keep[lab]; sizes = np.array([keep.sum() - 1 + 1])
        own = np.zeros(crest.shape, bool); own[:, :half - 80] = True if k == 1 else False  # overlap split at its middle, no blending
        if k == 2: own[:, 80:] = True
        crest &= own
        m = ndimage.binary_dilation(crest, iterations=4)
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), np.float32)[..., None] / 255
        out[:, x0:x0 + half] = new * m + out[:, x0:x0 + half] * (1 - m)
        print(seed, k, "crest blobs", int(ndimage.label(crest)[1]), flush=True)
    a = np.asarray(full).copy(); a[y0:y1] = np.clip(out, 0, 255).astype(np.uint8); full = Image.fromarray(a)
    full.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo.png"); cut(full, seed, "_kikyo")
    d = dk2(full); d.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo_dk2.png"); cut(d, seed, "_kikyo_dk2"); print(seed, "ok", flush=True)
