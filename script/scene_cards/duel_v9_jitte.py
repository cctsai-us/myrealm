"""Duel v9 plan B, step 1: keep the Z-Image picture (bodies, ground line, naginata) and redraw ONLY a box around the maid's raised hand and the
pole contact (SetLatentNoiseMask), text-only Qwen-Image-Edit on ai-02/0: her hand grips a short jitte held horizontally under the pole just
behind the blade. Everything outside the box is pasted back exactly. Args: dir stem x0,y0,x1,y1 seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM, BOX, SEEDS = Path(sys.argv[1]), sys.argv[2], tuple(int(v) for v in sys.argv[3].split(",")), [int(s) for s in sys.argv[4:]]
sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
SRC = Image.open(P / f"{STEM}.png").convert("RGB")
M = Image.new("L", SRC.size, 0); ImageDraw.Draw(M).rectangle(BOX, fill=255)
PROMPT = ("The woman's raised right hand holds a short iron jitte horizontally above her head: a straight iron rod only as long as her forearm, with one small "
          "hook prong near the handle and a red wrapped grip; her fingers wrap around the red grip and the jitte points forward toward the man. "
          "The man's naginata pole, just behind its curved blade, lies across the top of her jitte, pressed down on it. Her hand does not touch the blade. "
          "One jitte only, one naginata only. Keep everything else exactly the same.")
def one(seed):
    try:
        out = edit(SRC, PROMPT, seed, SRC.size, None, M).convert("RGB").resize(SRC.size)
        res = SRC.copy(); res.paste(out, (0, 0), M.filter(ImageFilter.GaussianBlur(3))); res.save(P / f"{STEM}_jt_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
