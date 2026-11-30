"""Duel v12 w5: one plain Qwen-Image-Edit-2511 edit (ai-02/0) on a single-figure AnyPose frame (832x1216, framing kept), picture 2 = approved sprite.
Modes: maidface = determined face, gritted teeth, eyes up-right on the thief; bandit34 = upper body turned 3/4 toward the viewer. Args: mode out_dir seed0 n in_png"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
MODE, OUT, SEED, N, P = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]); OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
REF = {"maidface": flat(Image.open(R / "maid_fight_jitte_v2.png")).crop((230, 60, 560, 390)), "bandit34": flat(Image.open(R / "b01_naginata_25d_0.55.png"))}[MODE]
PROMPT = {"maidface": "Change ONLY her facial expression: fierce and determined, eyebrows drawn down, teeth gritted and visible, her eyes looking up to the upper right at her opponent. "
                      "Keep her face shape and identity like picture 2, her two low twin ponytails, white headband, robe, raised arm and fist and what it holds, pose, size, position and white background exactly the same.",
          "bandit34": "Turn the masked man's upper body and head three-quarters toward the viewer so his white mask and his chest face the viewer, mask like picture 2 with blue eye slits and one thin gold crack. "
                      "Keep his leap, legs, both hands on the long wooden pole at the same places, the pole, his clothes, size, position and the white background the same."}[MODE]
frame = Image.open(P).convert("RGB")
def one(k):
    seed = SEED + k
    try:
        g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"fe1_{MODE}_{seed}.png"; g["22"]["inputs"]["image"] = f"fe2_{MODE}_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12fe"
        ed = run("comfyui_edit", g, "ai-02/0", {f"fe1_{MODE}_{seed}.png": b64(frame), f"fe2_{MODE}_{seed}.png": b64(REF)}).convert("RGB").resize(frame.size, Image.LANCZOS)
        ed.save(OUT / f"{MODE}_{seed}.png"); log(MODE, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(MODE, seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, range(N)))
log("DONE")
