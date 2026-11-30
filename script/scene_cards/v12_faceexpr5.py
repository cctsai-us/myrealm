"""Duel v12 w5: maid expression edit on a tight face crop of the final maid layer (plain Qwen-Image-Edit-2511, ai-02/0), 8x upscaled; saves each
edited crop (crop-size, white bg) for alignment + paste by v12_facepaste.py. Args: out_dir seed n maid_rgba"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, N, P = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]); OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
BOX = (350, 675, 460, 795)
im = Image.open(P).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); crop = bg.convert("RGB").crop(BOX).resize((880, 960), Image.LANCZOS)
PROMPT = ("Change ONLY her facial expression: fierce and determined, eyebrows drawn down and together, teeth CLENCHED and gritted, mouth closed tight showing clenched teeth, not shouting, eyes looking up to the upper right. "
          "Keep exactly the same framing, zoom, head size, head angle, position, hair, white headband, skin tone, lighting and drawing style. Do not zoom in. White background.")
def one(k):
    seed = SEED + k
    try:
        g = tpl("outfit_edit"); del g["22"]
        for n in ("5", "6"): g[n]["inputs"].pop("image2", None)
        g["21"]["inputs"]["image"] = f"fx_{seed}.png"; g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""
        g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 880, 960; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12fx"
        ed = run("comfyui_edit", g, "ai-02/0", {f"fx_{seed}.png": b64(crop)}).convert("RGB")
        ed.resize((BOX[2] - BOX[0], BOX[3] - BOX[1]), Image.LANCZOS).save(OUT / f"face_{seed}.png"); ed.save(OUT / f"face_{seed}_big.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, range(N)))
log("DONE")
