"""Owner 2026-11-26: weapons drawn from text came out wrong (jitte became a katana). Give the model a real photo of the weapon as
image 2 (Wikimedia Commons, used only as a shape reference), then the Anima 2.5D pass. Args: which in_png weapon_ref_png weapon_words person_prompt out_png seed"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
WHICH, IN, REFW, WORDS, PERSON, OUTP, SEED = sys.argv[1:8]; SEED = int(SEED)
sys.argv = ["chain", WHICH, str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])                              # helpers: run, edit, anima, flat, ... (pinned cards)
try:
    fight = edit(Image.open(IN).convert("RGBA").resize((832, 1216)), f"The person in image 1 holds the weapon shown in image 2 ({WORDS}) in a ready fighting grip, "
                 "exactly that shape and size, fully visible inside the picture. Keep the same person, face, hair, clothes, colours, pose, full body and white background.",
                 SEED, None, Image.open(REFW).convert("RGB"))
    out = anima(f"{PERSON}, holding {WORDS}", SEED + 1, fight, 0.4); out.save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
