"""Draw the dressed rift from scratch in the pose of the 3D rig (owner 11-28 "both"): his own prompt + OpenPose skeleton
(projected from the armature) as ControlNet. Model a = Qwen-Image-2512 + InstantX Qwen-Image-ControlNet-Union; model b =
Z-Image-Turbo + Z-Image-Turbo-Fun-Controlnet-Union (model patch). Base graphs = the official templates as in
~/dev/comfyui_tests/run_tests.py (qwen2512: 50 steps cfg 4 shift 3.1; zturbo: 8 steps cfg 1 res_multistep shift 3).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_posegen.py <a|b> <openpose json> <rift png> <out png> <strength> <end>"""
import base64, io, json, random, sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs
from rift_3d_skel import openpose_image                                               # noqa: E402

model, pose_json, rift, out = sys.argv[1:5]
st, en = float(sys.argv[5]), float(sys.argv[6])
V = json.loads((ROOT / "backend/data/global/facedetailer_ipadapters.json").read_text())["facedetailer_ipadapters"][0]["rift_3d"]
g0 = json.loads(Image.open(rift).info["prompt"])                                      # the graph that made this rift
pos, neg = g0["5"]["inputs"]["text"].replace(V["pose_drop"], ""), g0["6"]["inputs"]["text"]   # his own words, pose words removed (rift_3d.pose_drop)
skel = openpose_image(pose_json)
b = io.BytesIO(); skel.save(b, "PNG"); skel64 = base64.b64encode(b.getvalue()).decode()
W, H = V["width"], V["height"]
if model == "a":                                                                      # Qwen-Image-2512 + InstantX union
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2512_fp8_e4m3fn.safetensors", "weight_dtype": "default"}},
         "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
         "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
         "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.1}},
         "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": pos}},
         "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": neg}},
         "11": {"class_type": "LoadImage", "inputs": {"image": "pg_skel.png"}},
         "12": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": "Qwen-Image-InstantX-ControlNet-Union.safetensors"}},
         "13": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "control_net": ["12", 0], "image": ["11", 0],
                "vae": ["3", 0], "strength": st, "start_percent": 0.0, "end_percent": en}},
         "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
         "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["13", 0], "negative": ["13", 1], "latent_image": ["7", 0],
               "seed": random.randint(1, 2**31 - 1), "steps": 50, "cfg": 4.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
         "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
         "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": Path(out).stem}}}
else:                                                                                 # Z-Image-Turbo + Fun union patch
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
         "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
         "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
         "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
         "11": {"class_type": "LoadImage", "inputs": {"image": "pg_skel.png"}},
         "12": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
         "13": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["12", 0], "vae": ["3", 0], "image": ["11", 0],
                "strength": st, "start_percent": 0.0, "end_percent": en}},
         "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": pos}},
         "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
         "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
         "8": {"class_type": "KSampler", "inputs": {"model": ["13", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
               "seed": random.randint(1, 2**31 - 1), "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
         "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
         "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": Path(out).stem}}}
o = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {"pg_skel.png": skel64}}, 1800, gpu_id="ai-02/3")   # image card on ai-02
Path(out).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"])); print("job", o["job_id"], out, flush=True)
