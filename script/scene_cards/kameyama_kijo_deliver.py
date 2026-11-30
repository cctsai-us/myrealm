"""Deliver passing kameyama_kijo pictures: repair a bright 1-12 px strip at the very bottom edge (left by the edit/upscale on some page-3 seeds:
rows much brighter than the row 15 px above are replaced by that row), then _dk2 (same ramp as kameyama_kijo.py) and cut left/center/right 1290x2796
into <base>/dlv/ (staging; scp to the event output/ only after review). Args: base run:page:seed ..."""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
BASE = Path(sys.argv[1]); D = BASE / "dlv"; D.mkdir(exist_ok=True)
DEST = "ms:~/Downloads/my_realm/eras/honnoji_1582/sites/03_kameyama/kameyama_kijo/output/"
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def fix_bottom(im):
    a = np.asarray(im).copy(); H = a.shape[0]; ref = a[H - 16].astype(np.float32); fixed = 0
    for k in range(1, 16):                                            # walk up from the last row while rows are much brighter
        if a[H - k].astype(np.float32).mean() > ref.mean() + 8: a[H - k] = a[H - 16]; fixed = k
        else: break
    return Image.fromarray(a), fixed
outs = []
for spec in sys.argv[2:]:
    run, no, seed = spec.split(":")
    full, fixed = fix_bottom(Image.open(BASE / run / f"kameyama_kijo_{no}_full_s{seed}.png").convert("RGB"))
    d = dk2(full); W, H = d.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        p = D / f"kameyama_kijo_{no}_{pos}_s{seed}_dk2.png"; d.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(p); outs.append(str(p))
    print(spec, "bottom rows fixed", fixed)
# sending is a separate step after the crops in dlv/ are reviewed: scp -q -o BatchMode=yes dlv/<files> DEST
