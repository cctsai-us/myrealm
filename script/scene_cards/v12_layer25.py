"""Duel v12 w5: mandatory 2.5D Anima pass on ONE weapon-free figure layer (RGBA, composite coords), low denoise, prompt without weapon words so
nothing new is invented; RMBG gives the clean alpha. Anima pinned ai-02/2 / ai-01/3 alternating. Args: role denoise in_rgba... (writes <in>_L<den>.png)"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ROLE, DEN, INS = sys.argv[1], float(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(INS[0].parent)]
exec(src.split("def save(im, name)")[0])
TXT = {"maid": "a young woman with brown hair in two low twin ponytails, plain white hachimaki headband, one long light blue-white kosode robe to the ankles, orange sash, white shin wraps, straw sandals, raised right fist, left arm flung back, low lunge",
       "bandit": "a man wearing a smooth plain white full-face mask with ONE thin gold crack, dark indigo headband, messy black hair, blue-green kosode, tan sash, white trousers with green knee patches, white shin wraps, straw sandals, leaping, holding a plain wooden pole"}[ROLE]
NEG = "flat color, lowres, blurry, extra limbs, blade, sword, spear tip, extra weapons, many cracks, black eye holes, bare skin, revealing clothes, text, watermark, blonde hair"
def one(a):
    k, p = a
    try:
        im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
        a2 = tpl("new_maid"); a2["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, {TXT}, white background"; a2["6"]["inputs"]["text"] = NEG
        a2["8"]["inputs"]["seed"] = 1669000 + k; a2["10"]["inputs"]["filename_prefix"] = "duel12L"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"L_{p.stem}_{k}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = DEN; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"L_{p.stem}_{k}.png": b64(bg.convert("RGB"))}).save(p.with_name(f"{p.stem}_L{int(DEN*100)}.png")); log(p.name, "ok")
    except Exception as e:  # noqa: BLE001
        log(p.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(INS)))
log("DONE")
