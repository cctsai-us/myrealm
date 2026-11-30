"""Duel v8 step A (GPU0, comfyui_edit): remove the ghost of the erased weapons. Qwen-Edit with SetLatentNoiseMask on the band around the pasted
approved weapons MINUS the weapons themselves, so only the smear/ghost pixels are redrawn (as clothing, hands or white background); the approved
weapons stay pixel-exact (pasted back). Then step B = duel_v7_pass with the tight band on the cleaned composite. Args: dir seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, SEEDS = Path(sys.argv[1]), [int(s) for s in sys.argv[2:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
comp = Image.open(P / "composite.png").convert("RGB")
wa = np.maximum(np.array(Image.open(P / "layer_naginata_ns.png"))[..., 3], np.array(Image.open(P / "layer_jitte_ns.png"))[..., 3]) > 128
wpn = Image.fromarray((wa * 255).astype(np.uint8))
band = np.array(wpn.filter(ImageFilter.MaxFilter(41))) > 0; core = np.array(wpn.filter(ImageFilter.MaxFilter(5))) > 0
ghost = Image.fromarray(((band & ~core) * 255).astype(np.uint8)); ghost.save(P / "ghost_mask.png")
def one(seed):
    try:
        out = edit(comp, "Clean up this picture: remove the faint white smears and leftover ghost lines next to the two weapons. Fill those spots with what should be there: "
                   "the white background, the woman's white sleeve, or the man's hands and blue sleeve. Do not add or change any weapon, person, face or clothes.",
                   seed, comp.size, None, noise_mask=ghost.convert("RGB")).convert("RGB").resize(comp.size)
        out.paste(comp, (0, 0), Image.fromarray((core * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)))   # approved weapons exact
        out.save(P / f"composite_clean_s{seed}.png"); log(seed, "clean ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, SEEDS))
log("DONE")
