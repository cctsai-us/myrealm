# The owner's mym8_bg_1290x2796.py graph, sent through gpu_mgmt (never ComfyUI directly); models = the script's own picks.
import base64, sys
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt
D = Path(__file__).parent; SRC = D / "0001.png"
W, H_MID, PAD, OUT_W, OUT_H = 1296, 2304, 248, 1290, 2796
PROMPT = ("anime background art, cel shading, same lighting and colors, continuation of the scene, sky with clouds at top, "
          "cobblestone ground at bottom, no people, no text, high detail")
NEG = "people, character, text, watermark, frame, border, blurry, low quality, seam"
g = {
 "1": {"class_type": "LoadImage", "inputs": {"image": SRC.name}},
 "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}},
 "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
 "4": {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos", "width": W, "height": H_MID, "crop": "center"}},
 "5": {"class_type": "ImagePadForOutpaint", "inputs": {"image": ["4", 0], "left": 0, "top": PAD, "right": 0, "bottom": PAD, "feathering": 48}},
 "6": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "illustrious_xl_Illustrious-XL-v0.1.safetensors"}},
 "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["6", 1], "text": PROMPT}},
 "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["6", 1], "text": NEG}},
 "9": {"class_type": "VAEEncodeForInpaint", "inputs": {"pixels": ["5", 0], "vae": ["6", 2], "mask": ["5", 1], "grow_mask_by": 16}},
 "10": {"class_type": "KSampler", "inputs": {"model": ["6", 0], "positive": ["7", 0], "negative": ["8", 0], "latent_image": ["9", 0],
        "seed": 12345, "steps": 30, "cfg": 6.0, "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0}},
 "11": {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["6", 2]}},
 "12": {"class_type": "ImageCompositeMasked", "inputs": {"destination": ["11", 0], "source": ["4", 0], "x": 0, "y": PAD, "resize_source": False}},
 "13": {"class_type": "ImageCrop", "inputs": {"image": ["12", 0], "width": OUT_W, "height": OUT_H, "x": (W - OUT_W) // 2, "y": (H_MID + 2 * PAD - OUT_H) // 2}},
 "14": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": "mym8_bg_1290x2796_0001"}},
}
out = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {SRC.name: base64.b64encode(SRC.read_bytes()).decode()}}, 1800, gpu_id="ai-02/3")
(D / "0001_1290x2796.png").write_bytes(gpu_mgmt.fetch(out["files"][0]["url"])); print("ok", out.get("job_id"))
