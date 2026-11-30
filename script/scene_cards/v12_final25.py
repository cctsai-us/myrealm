"""Duel v12w (args: out_dir denoise comp...; flattens RGBA on white): 2.5D Anima pass 0.45 + RMBG straight on one-pass compositions (no identity edit), anima pinned ai-02/2 / ai-01/3 alternating. Args: out_dir comp_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, DEN, COMPS = Path(sys.argv[1]), float(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
def flatw(p):
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); return bg.convert("RGB")
def one(a):
    k, cp = a
    try:
        a2 = tpl("new_maid")
        a2["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, a young woman with brown hair in two low twin ponytails and white headband "
                                     "in a long light blue-white kosode to the ankles with orange sash, holding a black iron jitte with red grip upright, a man in a white full-face mask with a gold crack and blue-green kosode leaping with a naginata, full body, white background")
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = 1659000 + k; a2["10"]["inputs"]["filename_prefix"] = "duel12wa"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"wa_{cp.stem}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = DEN; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"wa_{cp.stem}.png": b64(flatw(cp))}).save(OUT / f"{cp.stem}_25d{int(DEN*100)}.png"); log(cp.name, "ok")
    except Exception as e:  # noqa: BLE001
        log(cp.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(COMPS)))
log("DONE")
