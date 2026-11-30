"""Owner 2026-11-26 "THE FIGHTING IS NOT REAL TWO OF THEM FIGHTING": draw a real clash first (Anima + mymaid25d, native 2.5D, text to image,
1344x768, 4 seeds, comfyui_anima) - bodies engaged, weapons in contact, motion; identity details (mask, headbands, weapons) are fixed afterwards
with the approved sprites / references. Args: out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT = Path(sys.argv[1]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
P = ("2people, dynamic action scene, a real fight at the moment of impact: a masked man lunges forward and thrusts a naginata polearm (long wooden pole, "
     "one curved blade) at a young woman, she twists her body and deflects the blade with a short iron jitte truncheon held in her right hand, sparks where "
     "the metal meets, her left hand pushing his shaft aside, both bodies leaning into the clash, feet braced, cloth and hair flying with motion. "
     "The woman: brown hair in two low twin ponytails, white hachimaki headband, light blue-white kosode tucked up with a red tasuki cord, orange sash, "
     "shin wraps, straw sandals. The man: smooth flat white full-face mask with narrow glowing blue eye slits and a thin gold crack through the right eye, "
     "dark indigo headband, short black hair, blue kosode, loose white momohiki trousers with green knee patches, white shin wraps, straw sandals. "
     "Sengoku Japan 1582, full bodies, plain white background, 2.5D semi-realistic anime illustration")
def one(i):
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {P}"
    g["6"]["inputs"]["text"] = NEG + ", katana, sword, standing still, static pose, posing, background scenery, blood"
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1344, 768; g["8"]["inputs"]["seed"] = 1584800 + i; g["10"]["inputs"]["filename_prefix"] = "action"
    try: run("comfyui_anima", g, None).save(OUT / f"action_{i}.png"); log(f"action_{i}.png ok")
    except Exception as e: log(i, "failed", type(e).__name__, str(e)[:150])  # noqa: BLE001
with ThreadPoolExecutor(4) as ex: list(ex.map(one, range(4)))
log("DONE")
