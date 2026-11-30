"""Duel v12 w5: the 2.5D pass mutates small approved details (jitte shape, mask eye slit and crack). Paste those regions back from the pre-pass image
with feathered masks; alpha there = max(post alpha, pre-composite alpha). Pure PIL. Args: post_rgba pre_rgb pre_alpha_src_rgba out_png box..."""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter
post = Image.open(sys.argv[1]).convert("RGBA"); pre = Image.open(sys.argv[2]).convert("RGB"); pa = Image.open(sys.argv[3]).convert("RGBA").getchannel("A")
boxes = [tuple(map(int, b.split(","))) for b in sys.argv[5:]]
m = Image.new("L", post.size, 0); d = ImageDraw.Draw(m)
for b in boxes: d.rectangle(b, fill=255)
m = m.filter(ImageFilter.GaussianBlur(6))
rgb = Image.composite(pre, post.convert("RGB"), m)
alpha = Image.composite(ImageChops.lighter(post.getchannel("A"), pa), post.getchannel("A"), m)
out = rgb.convert("RGBA"); out.putalpha(alpha); out.save(sys.argv[4])
