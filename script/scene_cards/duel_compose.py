"""Place a re-posed 2.5D maid (left) and bandit (right, facing her) on one transparent canvas so the jitte and the naginata pole overlap.
Bandit is drawn in front where they overlap. Writes one file per horizontal overlap. Args: maid_png bandit_png out_prefix"""
import sys
from PIL import Image
m = Image.open(sys.argv[1]).convert("RGBA"); b = Image.open(sys.argv[2]).convert("RGBA"); pre = sys.argv[3]
m = m.crop(m.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()); b = b.crop(b.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox())
Hh = 1000; m = m.resize((round(m.width * Hh / m.height), Hh), Image.LANCZOS); b = b.resize((round(b.width * Hh / b.height), Hh), Image.LANCZOS)
for ov in (0.30, 0.40):
    x_b = m.width - round(min(m.width, b.width) * ov)
    W = x_b + b.width + 80; c = Image.new("RGBA", (W, Hh + 80), (0, 0, 0, 0))
    c.alpha_composite(m, (40, 40)); c.alpha_composite(b, (40 + x_b, 40)); c.save(f"{pre}_ov{int(ov * 100)}.png")
    print(f"{pre}_ov{int(ov * 100)}.png")
