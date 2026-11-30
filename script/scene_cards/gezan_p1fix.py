"""Gezan page 1 fix. Root cause (checked): the clean edit keeps the forest and a small trail; the long white road and the grassland come from the
2.5D pass prompt ("winding mountain path"). So: no new edit; take the cleanest edit (p01_clean_s1593011: no houses, no artifacts) and redo only the
Anima + mymaid25d pass with the path de-emphasised and road/meadow in the negative; RealESRGAN x4 -> 3733x2800 -> 9:19.5 cuts. New files.
Args: out_dir denoise seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, DEN, SEEDS = Path(sys.argv[1]), float(sys.argv[2]), [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0])
clean = Image.open(OUT / "p01_clean_s1593011.png").convert("RGB")
W, H = 3733, 2800
def one(a):
    i, seed = a
    try:
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, "
                                    "aerial view of densely forested Mount Atago, thick cedar forest covering every slope and ridge, a very narrow dirt footpath at the bottom left "
                                    "partly hidden by trees, morning light, fresh green, Japan 1582, late May, early summer, no people, no text")
        g["6"]["inputs"]["text"] = ("photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, road, paved road, wide road, highway, "
                                    "white road, grassland, meadow, bare ridge, landslide, buildings, power lines, autumn leaves, red maple, snow, Mount Fuji, golden pavilion, "
                                    "modern objects, electric lights, signboard, night, darkness")
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "gzp1"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"gzp1_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[i % 2], {f"gzp1_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"atago_gezan_01_full_s{seed}.png"); w = round(H * 9 / 19.5)
        for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
            full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_gezan_01_{pos}_s{seed}.png")
        log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, list(enumerate(SEEDS))))
log("DONE")
