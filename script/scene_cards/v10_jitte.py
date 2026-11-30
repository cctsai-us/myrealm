"""Duel v10: AnyPose turned the maid's jitte into a sword. Qwen-Image-Edit (plain, no LoRA) repaints ONLY the weapon box (SetLatentNoiseMask),
image 2 = her approved sprite (the jitte to copy). Args: in_png card box(x0,y0,x1,y1) seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
IN, CARD, BOX, SEEDS = Path(sys.argv[1]), sys.argv[2], tuple(int(v) for v in sys.argv[3].split(",")), [int(s) for s in sys.argv[4:]]; sys.argv = ["chain", "bandit", str(IN.parent)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD
raw = Image.open(IN).convert("RGB").resize((832, 1216))
REF = flat(Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo/maid_fight_jitte_v2.png")).resize((832, 1216))
m = Image.new("L", raw.size, 0); ImageDraw.Draw(m).rectangle(BOX, fill=255)
PROMPT = ("Replace the sword the woman in image 1 holds above her head with the jitte from image 2: a short black iron rod about as long as her forearm, a red cord-wrapped grip "
          "in her hand, and one small iron hook prong next to the grip pointing along the rod. No blade, no guard, no sword. She holds it horizontally above her head the same way, "
          "her fingers wrapped around the red grip. Keep everything else in image 1 exactly the same.")
def one(seed):
    try:
        out = edit(raw, PROMPT, seed, ref=REF, noise_mask=m).convert("RGB").resize(raw.size)
        fin = raw.copy(); fin.paste(out, (0, 0), m.filter(ImageFilter.GaussianBlur(3)))
        fin.save(IN.with_name(f"{IN.stem}_jt_s{seed}.png")); log(IN.stem, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, SEEDS))
