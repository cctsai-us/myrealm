"""Rift mask step 3 of Meshy's head-pose pipeline, as written (owner 11-28): Load Image (his picture) -> ImageCompositeMasked
(aligned_mask.png over it) -> Load Image aligned_mask_depth.png -> Apply ControlNet (Depth) strength 0.85 -> KSampler (Inpaint)
denoise 0.36-0.40 with Meshy's prompt. SD model per the owner's paste: Animagine XL 3.1 + diffusers controlnet-depth-sdxl-1.0.
Values Meshy did not state are ComfyUI defaults. Settings: backend/data/templates/render/rift_mask_insert.json meshy_step3.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_mask_step3.py <aligned dir> <out dir> <picture.png>..."""
import base64, io, json, random, subprocess, sys                         # transport, graph, seed, scp, args
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                            # noqa: E402  the only way to the GPUs

ALIGNED, OUT, PICS = Path(sys.argv[1]), Path(sys.argv[2]), [Path(p) for p in sys.argv[3:]]
OUT.mkdir(parents=True, exist_ok=True)
S3 = json.loads((ROOT / "backend/data/templates/render/rift_mask_insert.json").read_text(encoding="utf-8"))["meshy_step3"]   # settings (data)


def b64(im):
    buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()


for pic in PICS:
    full = Image.open(pic).convert("RGBA")                               # his 2.5D picture
    mask = Image.open(ALIGNED / f"{pic.stem}_aligned_mask.png").convert("RGBA")   # step 2: the 3D mask on his face
    depth_full = Image.open(ALIGNED / f"{pic.stem}_aligned_mask_depth.png").convert("RGB")   # near-bright depth (Q10)
    x0, y0, x1, y1 = mask.getchannel("A").getbbox()                      # the mask's bounding box
    C = S3["crop"]                                                       # work size 768 (Meshy fix 2)
    e = S3["crop_expand"]                                                # mask box + 25-30 % each side (Meshy fix 2)
    side = int(max(x1 - x0, y1 - y0) * (1 + 2 * e))                      # tight square around the mask
    cx_, cy_ = (x0 + x1) // 2, (y0 + y1) // 2
    box = (cx_ - side // 2, cy_ - side // 2, cx_ - side // 2 + side, cy_ - side // 2 + side)   # PIL pads past the edge
    comp = full.copy(); comp.alpha_composite(mask)                       # ImageCompositeMasked: aligned_mask over the picture
    orig = Image.alpha_composite(Image.new("RGBA", comp.size, "white"), comp).convert("RGB").crop(box).resize((C, C), Image.BICUBIC)   # up to 768
    depth = depth_full.crop(box).resize((C, C), Image.BICUBIC)           # same window, same size
    a = np.array(mask.getchannel("A").crop(box).resize((C, C), Image.NEAREST))   # mask area at 768
    k, f = 2 * S3["dilate_px"] + 1, 2 * S3["feather_px"] + 1             # Q11: 10 px, gaussian 7 px
    inside = (a > 0).astype(np.uint8) * 255                              # the mask
    band = cv2.dilate(inside, np.ones((k, k), np.uint8)) - cv2.erode(inside, np.ones((k, k), np.uint8))   # Meshy: edges only (contact pass)
    a = cv2.GaussianBlur(band, (f, f), 0)                                # feathered edge band
    g = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": S3["ckpt"]}},                 # Animagine XL 3.1
         "11": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": S3["controlnet"]}},          # depth ControlNet
         "12": {"class_type": "LoadImage", "inputs": {"image": f"d_{pic.stem}.png"}},                        # aligned_mask_depth.png
         "13": {"class_type": "LoadImage", "inputs": {"image": f"c_{pic.stem}.png"}},                        # composite
         "14": {"class_type": "LoadImageMask", "inputs": {"image": f"m_{pic.stem}.png", "channel": "red"}},  # inpaint area
         "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": S3["prompt"]}},
         "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": S3["negative"]}},
         "15": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "control_net": ["11", 0],
                "image": ["12", 0], "strength": S3["strength"], "start_percent": 0.0, "end_percent": 1.0, "vae": ["1", 2]}},   # 0.85
         "21": {"class_type": "VAEEncode", "inputs": {"pixels": ["13", 0], "vae": ["1", 2]}},
         "22": {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["14", 0]}},  # KSampler (Inpaint)
         "8": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["15", 0], "negative": ["15", 1], "latent_image": ["22", 0],
               "seed": random.randint(1, 2**31 - 1), "steps": S3["steps"], "cfg": S3["cfg"], "sampler_name": S3["sampler"],
               "scheduler": S3["scheduler"], "denoise": S3["denoise"]}},                              # Q12
         "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["1", 2]}},
         "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": f"s3_{pic.stem}"}}}
    try:
        o = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {f"d_{pic.stem}.png": b64(depth), f"c_{pic.stem}.png": b64(orig),
                         f"m_{pic.stem}.png": b64(Image.fromarray(a).convert("RGB"))}}, 1800, gpu_id="ai-02/3")
        new = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGB").resize((C, C), Image.LANCZOS)
        head = Image.composite(new, orig, Image.fromarray(a)).resize((side, side), Image.LANCZOS)   # blend, back to size (Meshy)
        res = Image.alpha_composite(Image.new("RGBA", full.size, "white"), full).convert("RGB")
        res.paste(head, box[:2])                                         # back into the full picture
        res = res.convert("RGBA"); res.putalpha(full.getchannel("A"))    # his own cut-out kept
        (OUT / "s3").mkdir(exist_ok=True)
        name = OUT / "s3" / f"{pic.stem}_final.png"
        res.save(name); print(pic.name, "done", flush=True)
    except Exception as e:  # noqa: BLE001
        print(pic.name, "失敗", type(e).__name__, str(e)[:300], flush=True)
