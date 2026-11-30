"""Owner 2026-11-26 "THEY JUST LOOK TOO FLAT": give the 3 Atago backgrounds depth. Two ways per photo (center crop, originals untouched):
A) Qwen-Image-Edit-2511 restyle (comfyui_edit ai-02/0) into a semi-realistic 2.5D game environment with volumetric light, haze, depth of field;
B) Anima + mymaid25d img2img 0.46 (comfyui_anima ai-02/2) with the same depth words. 864x1872 -> 1290x2796, new files. Args: crops_dir out_dir"""
import base64, copy, io, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
CROPS, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
PAGE = {"01": "misty mountain path through tall cedar and pine trees, early morning fog", "02": "old stone stairs on a mountain slope, autumn maple leaves, moss",
        "03": "long stone stairs leading up to a mountain shrine, late afternoon"}
DEPTH = ("semi-realistic 2.5D game environment art with strong depth: volumetric god rays through the trees, atmospheric haze fading into the distance, "
         "depth of field with a soft blurred far background, strong light and shadow contrast, glossy highlights, detailed rocks, bark and leaves, "
         "cinematic lighting, painted not photographed, no people, no text")
def A(no):
    im = Image.open(CROPS / f"atago_scene_{no}_center_src.png").convert("RGB").resize((864, 1872), Image.LANCZOS)
    out = edit(im, f"Repaint image 1 ({PAGE[no]}) as a {DEPTH}. Keep the same composition, the same stairs, buildings and trees in the same places.", 1583900 + int(no), (864, 1872))
    out.convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_depthA_{no}.png"); log(f"atago_depthA_{no}.png", "ok")
def B(no):
    im = Image.open(CROPS / f"atago_scene_{no}_center_src.png").convert("RGB").resize((864, 1872), Image.LANCZOS)
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {PAGE[no]}, {DEPTH}, Japan 1582, Mount Atago"
    g["6"]["inputs"]["text"] = "flat, flat colors, cel shading, cartoon, photo, photograph, people, person, text, watermark, lowres, blurry, modern buildings, mount fuji"
    g["8"]["inputs"]["seed"] = 1583950 + int(no); g["10"]["inputs"]["filename_prefix"] = "depthB"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dB_{no}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.46; del g["7"]
    run("comfyui_anima", g, "ai-02/2", {f"dB_{no}.png": b64(im)}).convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_depthB_{no}.png"); log(f"atago_depthB_{no}.png", "ok")
def safe(f, no):
    try: f(no)
    except Exception as e: log(f.__name__, no, "failed", type(e).__name__, str(e)[:150])  # noqa: BLE001
with ThreadPoolExecutor(4) as ex:
    list(ex.map(lambda a: safe(*a), [(A, "03"), (B, "03"), (A, "01"), (B, "01"), (A, "02"), (B, "02")]))
log("DONE")
