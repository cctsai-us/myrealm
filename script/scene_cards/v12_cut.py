"""Duel v12 w5 step: 2.5D Anima pass 0.4 + RMBG on ONE AnyPose figure (alpha cut-out), anima pinned ai-02/2 / ai-01/3 alternating. Args: role in_png... (writes <in>_25d.png)"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ROLE, INS = sys.argv[1], [Path(p) for p in sys.argv[2:]]; sys.argv = ["chain", "bandit", str(INS[0].parent)]
exec(src.split("def save(im, name)")[0])
TXT = {"maid": "a young woman with brown hair in two low twin ponytails, white hachimaki headband, long light blue-white kosode robe to the ankles, orange sash, holding a short black iron jitte with red grip",
       "bandit": "a man in a smooth white full-face mask with a thin gold crack, dark indigo headband, blue-green kosode, white trousers with green knee patches, leaping with a naginata"}[ROLE]
def one(a):
    k, p = a
    try:
        a2 = tpl("new_maid"); a2["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, {TXT}, full body, white background"
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = 1664000 + k; a2["10"]["inputs"]["filename_prefix"] = "duel12cut"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"cut_{p.stem}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.4; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"cut_{p.stem}.png": b64(Image.open(p).convert("RGB"))}).save(p.with_name(p.stem + "_25d.png")); log(p.name, "ok")
    except Exception as e:  # noqa: BLE001
        log(p.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(INS)))
log("DONE")
