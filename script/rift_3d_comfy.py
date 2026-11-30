"""3D rig -> real rift (owner 11-28 plan A + C): txt2img from an empty canvas with the rift's own prompt + mask words;
OpenPose ControlNet (skeleton projected from the 3D armature) sets the pose, a depth ControlNet on the MASK ONLY sets the mask
shape, IP-Adapter carries colours/style from his 2D picture. Fixed values from global/facedetailer_ipadapters.json "rift_3d";
the ControlNet model / strength / end come from the command line (owner: try every combination).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_comfy.py \
  <mask depth png> <openpose json> <rift png> <level> <out png> <pose cn> <pose strength> <pose end> <depth strength> <depth end> [scp target]"""
import base64, io, json, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rift_3d_skel import openpose_image                                               # noqa: E402

mdepth, pose_json, rift, level, out, pose_cn = sys.argv[1:7]
ps, pe, ds, de = (float(v) for v in sys.argv[7:11])                                   # pose strength/end, depth strength/end
send = sys.argv[11] if len(sys.argv) > 11 else None
V = json.loads((ROOT / "backend/data/global/facedetailer_ipadapters.json").read_text())["facedetailer_ipadapters"][0]["rift_3d"]
MASKS = {m["level"]: m for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text())["rift_masks"]}
DRAW = json.loads((ROOT / "backend/data/templates/render/rift_mask_insert.json").read_text())["draw"]


def b64(im):
    """PIL picture -> base64 PNG for gpu_mgmt."""
    buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()


def on_white(path):
    """RGBA picture on white (Meshy Q30: transparency must not turn black)."""
    im = Image.open(path).convert("RGBA")
    return Image.alpha_composite(Image.new("RGBA", im.size, "#FFFFFF"), im).convert("RGB")


g0 = json.loads(Image.open(rift).info["prompt"])                                      # the graph that made this rift
pos = g0["5"]["inputs"]["text"].replace(DRAW["drop"], "") + DRAW["add"].format(mask=MASKS[int(level)]["prompt"])
neg = g0["6"]["inputs"]["text"] + DRAW["negative_add"]
pose_im = openpose_image(pose_json)
union = "union" in pose_cn                                                            # union promax needs its type set

graph = {
    "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": V["ckpt"]}},
    "3": {"class_type": "LoadImage", "inputs": {"image": "r3d_maskdepth.png"}},          # depth of the mask only
    "4": {"class_type": "LoadImage", "inputs": {"image": "r3d_ref.png"}},                # his 2D picture on white
    "16": {"class_type": "LoadImage", "inputs": {"image": "r3d_pose.png"}},              # skeleton from the 3D rig
    "5": {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter-plus_sdxl_vit-h.safetensors"}},
    "6": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"}},
    "7": {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["1", 0], "ipadapter": ["5", 0], "image": ["4", 0], "clip_vision": ["6", 0],
          "weight": V["ipa_weight"], "weight_type": V["ipa_weight_type"], "combine_embeds": V["ipa_combine"],
          "start_at": 0.0, "end_at": 1.0, "embeds_scaling": V["ipa_scaling"]}},
    "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": pos}},
    "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": neg}},
    "17": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": pose_cn}},
    "10": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": V["controlnet"]}},
    "18": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["8", 0], "negative": ["9", 0],
           "control_net": ["20", 0] if union else ["17", 0], "image": ["16", 0],
           "strength": ps, "start_percent": 0.0, "end_percent": pe}},                    # pose first
    "11": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["18", 0], "negative": ["18", 1],
           "control_net": ["21", 0] if union else ["10", 0], "image": ["3", 0],
           "strength": ds, "start_percent": 0.0, "end_percent": de}},                    # then the mask shape
    "12": {"class_type": "EmptyLatentImage", "inputs": {"width": V["width"], "height": V["height"], "batch_size": 1}},   # empty canvas
    "13": {"class_type": "KSampler", "inputs": {"model": ["7", 0], "positive": ["11", 0], "negative": ["11", 1], "latent_image": ["12", 0],
           "seed": V["seed"], "steps": V["steps"], "cfg": V["cfg"], "sampler_name": V["sampler"], "scheduler": V["scheduler"],
           "denoise": 1.0}},                                                             # whole picture drawn from the prompt
    "14": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["1", 2]}},
    "15": {"class_type": "SaveImage", "inputs": {"images": ["14", 0], "filename_prefix": Path(out).stem}},
}
if union:                                                                             # one union model, two control types
    graph["20"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["17", 0], "type": "openpose"}}
    graph["21"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["17", 0], "type": "depth"}}
o = gpu_mgmt.run("comfyui_qimage", {"workflow": graph, "images": {"r3d_ref.png": b64(on_white(rift)), "r3d_pose.png": b64(pose_im),
                 "r3d_maskdepth.png": base64.b64encode(Path(mdepth).read_bytes()).decode()}}, 1800, gpu_id="ai-02/2")
Path(out).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))
print(f"job {o['job_id']} -> {out}", flush=True)
if send:
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", out, send], check=False)        # straight to the Mac
