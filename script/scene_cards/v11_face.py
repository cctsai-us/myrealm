"""Duel v11_03: turn the maid's head to profile toward the bandit (right). Qwen-Image-Edit (plain) repaints ONLY the head box (SetLatentNoiseMask),
rest pasted back exactly. Args: in_rgb out_dir card box(x0,y0,x1,y1) seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
IN, OD, CARD, BOX, SEEDS = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], tuple(int(v) for v in sys.argv[4].split(",")), [int(s) for s in sys.argv[5:]]
sys.argv = ["chain", "bandit", str(OD)]; exec(src.split("def save(im, name)")[0]); EDIT = CARD
raw = Image.open(IN).convert("RGB").resize((832, 1216)); m = Image.new("L", raw.size, 0); ImageDraw.Draw(m).ellipse(BOX, fill=255)
P = ("Turn the young woman's head so that she looks to the right, her face in side profile facing the right edge of the picture, eyes focused to the right. "
     "Keep her exact same face, brown hair, two low ponytails and the plain white hachimaki headband tied at the back. Keep everything else exactly the same.")
def one(seed):
    try:
        out = edit(raw, P, seed, noise_mask=m).convert("RGB").resize(raw.size); fin = raw.copy(); fin.paste(out, (0, 0), m.filter(ImageFilter.GaussianBlur(6)))
        fin.save(OD / f"{IN.stem}_face_s{seed}.png"); log("face", seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
