"""Final view = v2 2.5D pass + from the edit: gold crack, eye holes (dark/blue glow) and mouth line pasted back (feathered), so identity
details match the approved front. Reads run1/<name>_edit.png + run1/v2/<name>_pass.png -> run1/final/<name>.png. Args: run_dir"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
RUN = Path(sys.argv[1]); FIN = RUN / "final"; FIN.mkdir(exist_ok=True)
for p in sorted((RUN / "v2").glob("*_pass.png")):
    name = p.name[:-9]; e = RUN / f"{name}_edit.png"
    ps = Image.open(p).convert("RGBA"); ed = Image.open(e).convert("RGB"); a = np.asarray(ed).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    inside = ndimage.binary_erosion(np.asarray(ps.getchannel("A")) > 200, iterations=6)
    gold = (r > 130) & (g > 95) & (b < 120) & (r - b > 50) & (r - g < 75) & (g - b > 25)
    dark = (a.max(-1) < 70) | ((b - r > 45) & (b > 120))          # eye holes, blue glow, mouth line (measured on the fronts)
    keep = ndimage.binary_dilation((gold | dark) & inside, iterations=2); keep = ndimage.binary_fill_holes(keep)
    m = Image.fromarray((keep * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2))
    out = ps.copy(); out.paste(Image.merge("RGBA", (*ed.split(), ps.getchannel("A"))), (0, 0), m); out.save(FIN / f"{name}.png"); print(name)
