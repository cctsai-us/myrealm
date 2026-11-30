"""Owner 2026-11-26 "the bandit with weapon does not look 2.5D": stronger Anima + mymaid25d pass (denoise from argv) on the accepted
grip picture. comfyui_anima ai-02/2. Args: in_png out_png denoise seed"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
IN, OUTP, DEN, SEED = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
P = ("1man, solo, adult Japanese man, low naginata fighting stance facing left, both hands gripping the naginata shaft apart, single curved blade forward, "
     "smooth flat white full-face mask with narrow blue-glowing eye slits and a thin gold crack through the right eye, dark indigo headband, black hair, "
     "blue kosode with a tasuki cord, loose white momohiki trousers with green knee patches, white shin wraps, straw waraji sandals, "
     "detailed soft shading, semi-realistic proportions, painterly lighting")
try:
    anima(P, SEED, Image.open(IN), DEN).save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
