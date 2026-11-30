"""02a redo: 1) Qwen-Image-Edit removes the modern metal handrail from the PHOTO (1008x1512 copy), nothing else changes (temple, stairs, trees
stay); 2) Anima + mymaid25d 2.5D pass at 0.5 (keeps the temple) + RealESRGAN x4; 3) scaled to 5504x8256. Two seeds. New files only."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
photo = ImageOps.exif_transpose(Image.open(SRC)).convert("RGB"); W, H = photo.size; small = photo.resize((1008, 1512), Image.LANCZOS)
def one(seed):
    try:
        clean = edit(small, "Remove the metal handrails and their posts completely from this photo. Where they were, continue the stone steps, stone edges, moss and plants "
                     "naturally. Keep everything else exactly the same: the temple building at the top of the stairs, the stairs, trees, red maple leaves, light and colours.", seed, (1008, 1512))
        clean.save(OUT / f"02a_norail_photo_{seed}.png")
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, old stone stairs on a mountain slope leading up to a small temple, red maple leaves, moss, 2.5D semi-realistic painted background, "
                                    "realistic lighting and depth, detailed textures rendered as a digital painting, subtle brush strokes, not a photograph, Japan 1582, no people, no handrails")
        g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, text, watermark, lowres, blurry, metal handrail, railing, stainless steel, modern"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "p02"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"p02_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        out = run("comfyui_anima", g, None, {f"p02_{seed}.png": b64(clean.convert("RGB").resize((1008, 1512)))}).convert("RGB")
        name = f"02a_25d_v2_full_{W}x{H}_{seed}.png"; out.resize((W, H), Image.LANCZOS).save(OUT / name); log(name, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:150])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, [1584901, 1584911]))
log("DONE")
