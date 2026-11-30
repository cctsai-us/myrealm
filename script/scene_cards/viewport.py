"""Owner 2026-11-26 "CUT THE FINISHED PIC TO FIT THE VIEWPORT": from a finished full-size picture, cut 9:19.5 (full height) left / center /
right and scale to the 1290x2796 viewport. New files next to it. Args: finished_png"""
import sys
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
p = Path(sys.argv[1]); im = Image.open(p).convert("RGB"); W, H = im.size; w = round(H * 9 / 19.5)
for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
    out = p.with_name(p.stem.replace("_full_", "_viewport_") + f"_{pos}.png")
    im.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(out); print(out.name)
