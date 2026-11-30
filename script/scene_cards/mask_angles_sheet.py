"""Review sheet per mask: approved front + every v3 view (name under each), for the full-size check. Args: angles_dir mask_id"""
import sys, glob, os
from PIL import Image, ImageDraw
D, M = sys.argv[1], sys.argv[2]
FR = {"1_white": "mask_1_white.png", "2_gray": "mask_2_gray.png", "3_crimson": "mask_3_crimson.png", "4_fox": "mask_4_fox_front_p65.png", "5_oni": "mask_5_oni_front_p65.png"}
fs = [f"{D}/src/{FR[M]}"] + [f for f in sorted(glob.glob(f"{D}/run1/v3/mask_{M}_*.png")) if not f.endswith("_pass.png")]
W = Image.new("RGB", (400 * 5, 430 * ((len(fs) + 4) // 5)), "white"); d = ImageDraw.Draw(W)
for i, f in enumerate(fs):
    im = Image.open(f).convert("RGBA"); im.thumbnail((400, 400)); b = Image.new("RGBA", im.size, (255, 255, 255, 255)); b.alpha_composite(im)
    x, y = (i % 5) * 400, (i // 5) * 430; W.paste(b.convert("RGB"), (x, y)); d.text((x + 5, y + 405), os.path.basename(f)[:-4], fill="black")
W.save(f"{D}/sheet_{M}.jpg"); print(len(fs) - 1, "views")
