"""Probe: let the 2.5D model itself (Anima + mymaid25d) re-render the whole clash at high denoise from the pose-controlled step1 images (which show a real
clash), so the result is truly 2.5D, not flat. Anima cards ai-02/1 and ai-02/2. New files. Args: dir denoise seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, DEN, SEEDS = Path(sys.argv[1]), float(sys.argv[2]), [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
def one(a):
    i, seed = a
    try:
        im = Image.open(P / f"duel_pose_weapons_s{seed}.png").convert("RGB")
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, detailed, 2people, fighting, a short iron jitte with red grip blocking a naginata pole with one curved blade, dynamic action, motion, "
                                    "a young adult woman with brown hair in low twin ponytails and white hachimaki headband in light blue-white kosode and orange sash blocking, "
                                    "a man in a smooth white full-face mask with dark indigo headband and blue-green kosode attacking, full body, white background")
        g["6"]["inputs"]["text"] = "flat color, cel shading only, lineart, sketch, lowres, blurry, extra limbs, bare skin, revealing clothes, text, watermark, blonde hair"
        g["8"]["inputs"]["seed"] = seed + 11; g["10"]["inputs"]["filename_prefix"] = "dhi"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dhi_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
        run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[i % 2], {f"dhi_{seed}.png": b64(im)}).save(P / f"duel_hiw{int(DEN * 100)}_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, list(enumerate(SEEDS))))
log("DONE")
