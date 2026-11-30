"""Owner: "FOLLOW THE CRACKS ON BOTH FOX AND THE DEVIL". Same recipe that made the fox/oni cracks: Qwen-Image-Edit adds the crack (reference = the
approved fox p65 front), then the 2.5D pass (masks5_pass_nf, run after). Input = the crack-free white master (same shape as approved).
Writes <stem>_edit.png for masks5_pass_nf. Args: masks5_dir seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
M5, SEEDS = Path(sys.argv[1]), [int(s) for s in sys.argv[2:]]
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
sys.argv = ["chain", "bandit", str(M5)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
def white(p):
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); return bg.convert("RGB")
base = white(M5 / "master/master_white_25d_v4_nocrack_d55_s1595042.png"); ref = white(M5 / "p65_fox_front_full.png")
P = ("Add a crack to the mask in image 1 drawn exactly like the crack on the fox mask in image 2: a thin jagged gold kintsugi crack with small zig-zags "
     "and branches, running from the top edge down through the right eye to the chin. Keep the mask in image 1 exactly the same otherwise: its shape, "
     "white glossy surface, narrow eye slits with blue glow, thin mouth line. Do not copy the fox. Plain white background.")
def one(seed):
    try:
        edit(base, P, seed, (1024, 1024), ref).convert("RGB").save(M5 / f"blank_fx{seed}_edit.png"); log(seed, "edit ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
