"""Duel v9 plan B, step 2: identity_lock fixes as masked text-only Qwen-Image-Edit (ai-02/0), only inside the given boxes, rest pasted back
exactly: maid hair -> two low twin ponytails; maid trousers -> long light blue-white kosode to the shins; bandit -> green knee patches.
Args: dir stem hairbox legbox kneebox seed...  (boxes x0,y0,x1,y1)"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM = Path(sys.argv[1]), sys.argv[2]; BOXES = [tuple(int(v) for v in b.split(",")) for b in sys.argv[3:6]]; SEEDS = [int(s) for s in sys.argv[6:]]
sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
SRC = Image.open(P / f"{STEM}.png").convert("RGB")
M = Image.new("L", SRC.size, 0); d = ImageDraw.Draw(M)
for b in BOXES: d.rectangle(b, fill=255)
PROMPT = ("Change only these things and keep everything else exactly the same, same poses, same faces, same weapons: "
          "1) the woman's brown hair is tied in two low twin ponytails, one behind each ear, hanging to her shoulders, with the same white headband; "
          "2) the woman wears no trousers: her long light blue-white kosode reaches down to her shins, with white shin wraps and sandals below, same stance; "
          "3) the man's loose white trousers have large dark green cloth patches sewn on both knees.")
def one(seed):
    try:
        out = edit(SRC, PROMPT, seed, SRC.size, None, M).convert("RGB").resize(SRC.size)
        res = SRC.copy(); res.paste(out, (0, 0), M.filter(ImageFilter.GaussianBlur(3))); res.save(P / f"{STEM}_id_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
