"""Duel v12 w5: single-figure outfit fix on the AnyPose maid (pose is right, clothes copied from the pose ref). Plain Qwen-Image-Edit-2511 (ai-02/0):
picture 1 = AnyPose maid, picture 2 = approved maid sprite. img2img from picture 1 at denoise DEN so the pose stays. Args: out_dir seed denoise in_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, DEN, INS = Path(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), [Path(p) for p in sys.argv[4:]]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
REF = flat(Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo/maid_fight_jitte_v2.png"))
PROMPT = ("Dress the woman in picture 1 exactly like the woman in picture 2: one long light blue-white kosode robe that reaches her ankles, closed, with the tasuki cord and the orange sash, "
          "NO trousers, white shin wraps and straw sandals with orange straps; brown hair in two low twin ponytails like picture 2, plain white hachimaki headband, her face like picture 2. "
          "Keep her exact pose from picture 1: the low deep lunge, the raised right fist holding the short black jitte with red grip pointing up, the left arm flung back. White background.")
def one(a):
    k, p = a; seed = SEED + k
    try:
        im = Image.open(p).convert("RGB"); g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"of1_{seed}.png"; g["22"]["inputs"]["image"] = f"of2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""
        g["40"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}}; g["8"]["inputs"]["latent_image"] = ["40", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12of"
        run("comfyui_edit", g, "ai-02/0", {f"of1_{seed}.png": b64(im), f"of2_{seed}.png": b64(REF)}).convert("RGB").resize(im.size).save(OUT / f"{p.stem}_of{int(DEN*100)}_{seed}.png"); log(p.name, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(p.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(INS)))
log("DONE")
