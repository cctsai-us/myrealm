"""Step 2 again from the already-cleaned photo (no new edit): Anima + mymaid25d 2.5D pass at a lower denoise so the composition (stairs, temple)
stays where the photo has it, + RealESRGAN x4, scaled to the original size. Args: clean_png orig_w orig_h out_png denoise seed words"""
import sys
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
CL, W, H, OUTP, DEN, SEED, WORDS = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], float(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]; exec(src.split("def save(im, name)")[0])
clean = Image.open(CL).convert("RGB")
g = tpl("new_maid")
g["5"]["inputs"]["text"] = (f"mymaid25d, {WORDS}, 2.5D semi-realistic painted background, realistic lighting and depth, detailed textures rendered as a digital painting, "
                            "subtle brush strokes, not a photograph, Japan 1582, no people, no handrails")
g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, text, watermark, lowres, blurry, metal handrail, railing, stainless steel, modern"
g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "sfc"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"sfc_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
try:
    run("comfyui_anima", g, None, {f"sfc_{SEED}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS).save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:150])
