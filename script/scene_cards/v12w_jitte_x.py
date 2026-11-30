"""Duel v12w: short whole-image Qwen-Image-Edit-2511 (plain, ai-02/0) that only puts the approved jitte (picture 2 = approved maid sprite) into the maid's
raised hand on a one-pass composition; no paste-back (crop/box pastes broke geometry). Args: out_dir seed comp_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, COMPS = Path(sys.argv[1]), int(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
REF = flat(Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo/maid_fight_jitte_v2.png"))
PROMPT = ("In picture 1 the woman on the left holds a long thin rod upright in her raised right fist, crossing the man's naginata pole. Replace only that long rod with the jitte "
          "from picture 2: a SHORT black iron rod about forearm length with a red wrapped grip in her fist and a small hook at the grip end, held upright at the same angle so its tip "
          "touches the naginata pole. Keep the naginata, the man, her pose and everything else in picture 1 exactly the same.")
def one(a):
    k, cp = a; seed = SEED + k
    try:
        comp = Image.open(cp).convert("RGB"); g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"wj1_{seed}.png"; g["22"]["inputs"]["image"] = f"wj2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""
        g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = comp.size; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12wj"
        run("comfyui_edit", g, "ai-02/0", {f"wj1_{seed}.png": b64(comp), f"wj2_{seed}.png": b64(REF)}).convert("RGB").resize(comp.size).save(OUT / f"{cp.stem}_j{seed}.png"); log(cp.name, "ok")
    except Exception as e:  # noqa: BLE001
        log(cp.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(COMPS)))
log("DONE")
