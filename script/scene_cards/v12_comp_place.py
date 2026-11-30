"""Duel v12 w5: place two RGBA figure cut-outs back where they stood in the layout (C_s1661001). Each AnyPose output frame == the padded 832x1216 ref
of that fighter's crop, so the inverse of that pad/resize maps it back. Pure PIL, no GPU. Args: out_png maid_rgba bandit_rgba"""
import sys
from PIL import Image
CROPS = {"maid": (60, 380, 700, 1130), "bandit": (300, 80, 1216, 1110)}      # crop boxes used for the refs (same as w5 ref builder)
W0, H0 = 1216, 1152
def place(canvas, fig, box):
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
    H = max(h, int(w * 1216 / 832)); W = int(H * 832 / 1216)                     # padded ref size before resize to 832x1216
    f = fig.convert("RGBA").resize((W, H), Image.LANCZOS)
    canvas.alpha_composite(f, (x0 - (W - w) // 2, y0 - (H - h)))                 # ref pasted crop at ((W-w)//2, H-h)
out, maid, bandit = sys.argv[1], Image.open(sys.argv[2]), Image.open(sys.argv[3])
big = Image.new("RGBA", (W0 + 800, H0 + 800), (0, 0, 0, 0)); off = 400          # margin so negative offsets work
def placed(fig, box): x0, y0, x1, y1 = box; place(big, fig, (x0 + off, y0 + off, x1 + off, y1 + off))
placed(bandit, CROPS["bandit"]); placed(maid, CROPS["maid"])                     # maid in front
big.crop((off, off, off + W0, off + H0)).save(out)
