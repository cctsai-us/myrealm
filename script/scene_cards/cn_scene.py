"""Structure-locked restyle (owner 2026-11-26 "I WANT A SOLUTION"): 1) Z-Image-Turbo + Z-Image-Turbo-Fun-Controlnet-Union driven by the Canny
edges of the cleaned photo draws a full illustration with the photo's exact layout (comfyui_image pinned ai-02/3, where the patch is);
2) Anima + mymaid25d light pass 0.35 for the maid 2.5D look + RealESRGAN x4 (comfyui_anima); 3) scaled to the original size. New files.
Args: clean_png out_png W H seed words"""
import sys
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
CL, OUTP, W, H, SEED, WORDS = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]; exec(src.split("def save(im, name)")[0])
clean = Image.open(CL).convert("RGB"); w, h = clean.size
STY = ("2.5D semi-realistic anime background painting, painterly, soft cel shading with realistic lighting and depth, detailed, game key-art, Japan 1582, "
       "no people, no text, no handrails")
g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
     "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
     "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
     "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
     "50": {"class_type": "LoadImage", "inputs": {"image": f"cn_{SEED}.png"}},
     "51": {"class_type": "Canny", "inputs": {"image": ["50", 0], "low_threshold": 0.15, "high_threshold": 0.4}},
     "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
     "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.85, "image": ["51", 0]}},
     "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": f"{WORDS}, {STY}"}},
     "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
     "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
     "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": SEED,
           "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
     "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
     "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "cnscene"}}}
try:
    ill = run("comfyui_image", g, "ai-02/3", {f"cn_{SEED}.png": b64(clean)}).convert("RGB"); ill.save(OUTP.replace(".png", "_step1.png")); log("step1 ok")
    a = tpl("new_maid")
    a["5"]["inputs"]["text"] = f"mymaid25d, {WORDS}, {STY}"
    a["6"]["inputs"]["text"] = "photo, photorealistic, people, text, watermark, lowres, blurry, metal handrail, railing, modern"
    a["8"]["inputs"]["seed"] = SEED + 1; a["10"]["inputs"]["filename_prefix"] = "cnscene25"
    a["20"] = {"class_type": "LoadImage", "inputs": {"image": f"cn25_{SEED}.png"}}; a["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    a["8"]["inputs"]["latent_image"] = ["21", 0]; a["8"]["inputs"]["denoise"] = 0.35; del a["7"]
    a["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
    a["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; a["10"]["inputs"]["images"] = ["41", 0]
    run("comfyui_anima", a, None, {f"cn25_{SEED}.png": b64(ill)}).convert("RGB").resize((W, H), Image.LANCZOS).save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
