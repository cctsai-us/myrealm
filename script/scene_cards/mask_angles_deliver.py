"""Pick each view's passing v3 picture (latest run first, skipping that run's rejects), crop to the mask with a 10% margin,
size by its own drawing: L 1024 / M 512 / S 256 px, transparent. Writes angles/deliver/mask_<n>_<color>_<angle>_<L|M|S>.png. Args: angles_dir names..."""
import sys
from pathlib import Path
from PIL import Image
A = Path(sys.argv[1]); OUT = A / "deliver"; OUT.mkdir(exist_ok=True); PX = {"L": 1024, "M": 512, "S": 256}
for name in sys.argv[2:]:
    for r in ("run3", "run2", "run1"):
        p = A / r / "v3" / f"{name}.png"; rej = A / r / "rejects.txt"
        if p.exists() and not (rej.exists() and name in rej.read_text().split()): break
    else: print("MISSING", name); continue
    im = Image.open(p).convert("RGBA"); bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox(); c = im.crop(bb)
    m = max(c.size) * 110 // 100; sq = Image.new("RGBA", (m, m), (0, 0, 0, 0)); sq.alpha_composite(c, ((m - c.width) // 2, (m - c.height) // 2))
    px = PX[name[-1]]; sq.resize((px, px), Image.LANCZOS).save(OUT / f"{name}.png"); print(name, r)
