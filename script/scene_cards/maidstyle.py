"""Owner 2026-11-26 "THEY SHOULD MATCH THE STYLE OF OUR MAIDS": the maids are drawn by Anima + mymaid25d_anima_c_e3 with a plain prompt
(setting new_maid_prompt: "mymaid25d, ..."), so the backgrounds use the same graph and the LoRA at a higher strength (0.9 instead of 0.5,
because the LoRA was trained on figures and shows less on scenery), plain prompt in the same wording, img2img 0.5 from the photo crop.
comfyui_anima pinned ai-02/2 and ai-02/1, each job sent once; new files. Args: crops_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
CROPS, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
PAGE = {"01": "misty mountain path through tall cedar and pine trees, morning fog", "02": "old stone stairs on a mountain slope, red maple leaves, moss",
        "03": "long stone stairs leading up to a mountain shrine"}
def one(a):
    i, no, lora = a; name = f"atago_maidstyle_{no}_l{int(lora * 10)}_{i}.png"
    im = Image.open(CROPS / f"atago_scene_{no}_center_src.png").convert("RGB").resize((864, 1872), Image.LANCZOS)
    g = tpl("new_maid"); g["4"]["inputs"]["strength_model"] = lora
    g["5"]["inputs"]["text"] = f"mymaid25d, scenery, no humans, {PAGE[no]}, Japan, detailed background"
    g["6"]["inputs"]["text"] = "lowres, worst quality, low quality, text, watermark, people, person, 1girl, photo, mount fuji"
    g["8"]["inputs"]["seed"] = 1584000 + i; g["10"]["inputs"]["filename_prefix"] = "mstyle"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"ms_{i}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
    try:
        run("comfyui_anima", g, ("ai-02/2", "ai-02/1")[i % 2], {f"ms_{i}.png": b64(im)}).convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / name); log(name, "ok")
    except Exception as e:  # noqa: BLE001
        log(name, "failed", type(e).__name__, str(e)[:150])
with ThreadPoolExecutor(4) as ex:
    list(ex.map(one, [(i, no, l) for i, (no, l) in enumerate([("03", 0.9), ("01", 0.9), ("02", 0.9), ("03", 1.0), ("01", 1.0), ("02", 1.0)])]))
log("DONE")
