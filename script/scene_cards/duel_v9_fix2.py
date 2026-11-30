"""Duel v9 step A2 (Z-Image already drew the naginata; add her jitte under the pole): Z-Image gave the right bodies (same ground, jitte hand overhead, fist at chest) but one shared sword and loose identity.
Qwen-Image-Edit (ai-02/0): image 1 = that picture, image 2 = the approved maid + bandit sprites; replace the sword with her jitte + his
naginata in the owner's contact layout and restore both identities, poses kept. Args: dir stem seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
PAIR = Image.new("RGBA", (1664, 1216), "white")
for k, n in enumerate(("maid_fight_jitte_v2.png", "b01_naginata_25d_0.55.png")): PAIR.alpha_composite(Image.open(R / n).convert("RGBA"), (k * 832, 0))
PAIR = PAIR.convert("RGB")
SRC = Image.open(P / f"{STEM}.png").convert("RGB")
PROMPT = ("Edit image 1. Keep both people's poses, positions, body sizes, both feet on the same ground line, the framing and the plain white background exactly. "
          "Keep the man's naginata but make it exactly like image 2 (long dark wooden pole, one gently curved blade at the far end). The woman's raised right hand holds a short iron jitte horizontally above her head: an iron rod only "
          "as long as her forearm, one small hook prong near the handle, red wrapped grip, her fingers wrapped around the red grip. "
          "The man holds a naginata with both hands apart on it: a long dark wooden pole with one gently curved single-edged blade on the far end, like the man in image 2. "
          "He chops down at her: the part of the pole just behind the blade rests on top of her jitte, and the curved blade reaches past her head on the left. "
          "Her left hand stays a clenched fist in front of her chest; both of her hands are fully visible with five fingers. "
          "Make the woman look exactly like the woman in image 2: same face, brown hair in two low twin ponytails, white hachimaki headband, long light blue-white kosode "
          "with tasuki cord and orange sash, white shin wraps, sandals. Make the man look exactly like the man in image 2: the same smooth flat white full-face mask with narrow "
          "slanted blue eye slits, thin straight mouth line and a thin gold crack from the top through the right eye, dark indigo headband, short messy black hair, blue-green kosode, "
          "loose white trousers with green knee patches, white shin wraps, straw sandals. No sword, no katana, no extra weapons.")
def one(seed):
    try:
        g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"fx1_{seed}.png"; g["22"]["inputs"]["image"] = f"fx2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1536, 1024
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "v9fix"
        run("comfyui_edit", g, "ai-02/0", {f"fx1_{seed}.png": b64(SRC), f"fx2_{seed}.png": b64(PAIR)}).convert("RGB").save(P / f"{STEM}_fix2_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
