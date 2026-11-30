"""Owner 2026-11-26 "bandit with weapon - look a bit weird": the naginata did not pass through his hands (both fists stacked in the
middle, the shaft behind the shoulder). Redraw the pose from the standing masked bandit with an explicit two-hand grip, then the 2.5D
pass; the face/mask area of the edit is protected from the 2.5D pass. Args: masked_png out_png seed"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
IN, OUTP, SEED = sys.argv[1], sys.argv[2], int(sys.argv[3]); sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
P = ("1man, solo, Japanese man, black hair, dark indigo headband, smooth flat white full-face mask with narrow blue-glowing eye slits and a thin gold crack, "
     "patched blue-green farmer's kosode, loose momohiki trousers with green patches, white shin wraps, straw waraji sandals")
try:
    fight = edit(Image.open(IN).convert("RGBA").resize((832, 1216)),
        "Change only the pose: the masked man in image 1 stands in a low naginata fighting stance facing left, holding a naginata (a long wooden pole with "
        "one gently curved blade at the far end) with BOTH hands wrapped around the shaft and spaced about 60 cm apart: left hand forward near the blade "
        "end, right hand back near the butt end; the shaft runs straight through both fists, diagonally in front of his body, blade pointing forward-up to "
        "the left, the butt end behind him low to the right. Natural correct hands and arms. Keep the same mask, headband, hair, clothes, colours, full body, "
        "white background.", SEED)
    out = anima(f"{P}, low naginata stance facing left, both hands gripping the naginata shaft apart, blade forward", SEED + 1, fight, 0.4)
    out.save(OUTP); fight.save(OUTP.replace(".png", "_flat.png")); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
