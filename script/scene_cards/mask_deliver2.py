"""Deliver passing views: args target=source (source = run/v3 path, relative to angles dir). Crop to mask + 10% margin, size by target
letter (L 1024 / M 512 / S 256), transparent, then upload to ms views/. Keeps every local file."""
import sys, subprocess
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage
A = Path("/media/cctsai/ai-data-02/cctsai/myrealm/masks5/angles"); OUT = A / "deliver"; OUT.mkdir(exist_ok=True); PX = {"L": 1024, "M": 512, "S": 256}
done = []
for pair in sys.argv[1:]:
    tgt, src = pair.split("=")
    im = Image.open(A / f"{src}.png").convert("RGBA")
    a = np.asarray(im).copy(); al = a[..., 3] > 128; holes = ndimage.binary_fill_holes(al) & ~al   # RMBG cut-throughs inside the mask
    if holes.any():
        hz = ndimage.binary_dilation(holes, iterations=1)
        if "oni" in tgt: a[hz, :3] = (22, 18, 20)                    # seen through the open mouth: the front shows a dark interior
        a[hz, 3] = 255; im = Image.fromarray(a, "RGBA"); print(tgt, "filled", int(holes.sum()), "px")
    bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox(); c = im.crop(bb)
    m = max(c.size) * 110 // 100; sq = Image.new("RGBA", (m, m), (0, 0, 0, 0)); sq.alpha_composite(c, ((m - c.width) // 2, (m - c.height) // 2))
    p = OUT / f"{tgt}.png"; sq.resize((PX[tgt[-1]],) * 2, Image.LANCZOS).save(p); done.append(str(p)); print(tgt, "<-", src)
subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *done, "ms:~/Downloads/my_realm/figures/rift/masks/views/"], check=True); print("uploaded", len(done))
