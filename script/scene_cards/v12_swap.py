"""Duel v12 step 2 (approach D in duel_research.md): the one-pass two-fighter picture keeps the composition (image 1); plain Qwen-Image-Edit-2511
(comfyui_edit, plain edit -> ai-02/0 per 0050tech; ai-02/1 holds the AnyPose model) dresses the left fighter as the approved maid (image 2) and the right one as the approved
bandit_01 (image 3), with their real weapons. Then the mandatory Anima 2.5D pass 0.45 + RMBG (ai-02/2 or ai-01/3). Args: out_dir seed raw_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, RAWS = Path(sys.argv[1]), int(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
MAID, BAND = flat(Image.open(R / "maid_fight_jitte_v2.png")), flat(Image.open(R / "b01_naginata_25d_0.55.png"))   # approved sprites
PROMPT = ("Keep picture 1 exactly: the same two fighters, the same poses, body angles, positions, sizes, ground shadows and composition, white background. "
          "Only change who they are. The woman on the left becomes the woman in picture 2: same face, brown hair in two low ponytails, white hachimaki headband, "
          "light blue-white kosode, orange sash, shin wraps, sandals. Her sword is replaced by the jitte from picture 2: a short iron rod about forearm length with one small hook prong "
          "near the red wrapped grip, held in the same hand at the same spot, catching the opponent's pole. The man on the right becomes the man in picture 3: the same smooth white "
          "full-face mask with blue eye slits and a thin gold crack, dark indigo headband, messy black hair, blue-green kosode with the collar closed, white trousers with green knee "
          "patches, shin wraps, straw sandals. His weapon is the naginata from picture 3: a long wooden pole held with both hands, one curved blade at the far end. "
          "Anime game illustration, clean lines, no text.")
def one(a):
    k, raw = a; seed = SEED + k
    try:
        if (OUT / f"{raw.stem.replace('_raw', '')}_sw{seed}_25d.png").exists(): return
        comp = Image.open(raw).convert("RGB"); EP = OUT / f"{raw.stem.replace('_raw', '')}_sw{seed}.png"
        g = tpl("outfit_edit")
        g["23"] = {"class_type": "LoadImage", "inputs": {"image": f"sw3_{seed}.png"}}
        for n in ("5", "6"): g[n]["inputs"]["image3"] = ["23", 0]
        g["21"]["inputs"]["image"] = f"sw1_{seed}.png"; g["22"]["inputs"]["image"] = f"sw2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""
        g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = comp.size
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12sw"
        ed = Image.open(EP).convert("RGB") if EP.exists() else run("comfyui_edit", g, "ai-02/0", {f"sw1_{seed}.png": b64(comp), f"sw2_{seed}.png": b64(MAID), f"sw3_{seed}.png": b64(BAND)}).convert("RGB")
        ed.save(OUT / f"{raw.stem.replace('_raw', '')}_sw{seed}.png")
        a2 = tpl("new_maid")
        a2["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, a young woman with brown twin ponytails and white headband "
                                     "in a light blue-white kosode with orange sash holding a short iron jitte, a man in a white full-face mask and blue-green kosode holding a naginata, full body, white background")
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "duel12sw25"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"sw25_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.45; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"sw25_{seed}.png": b64(ed)}).save(OUT / f"{raw.stem.replace('_raw', '')}_sw{seed}_25d.png"); log(raw.name, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(raw.name, seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(RAWS)))
log("DONE")
