# 提案：用 3D 模型產出真正的 rift（穿衣服、戴面具）

2026-11-28 myrealm_07。數值依你 11-28 同意的那組；prompt 全部來自現有資料，不另寫。

## 檔案

```
script/rift_3d_render.py   （新）Blender：渲染 3D 模型的彩圖 + 16-bit 深度圖
script/rift_3d_comfy.py    （新）ComfyUI：深度 ControlNet + IP-Adapter + img2img，經 gpu_mgmt
```

## 用到的現有資料（不寫死在程式裡）

- 3D 模型：`.../dl_untrusted/rigged_check/male_mask_lv5_rigged_fixed.glb`
- rift 原圖：`.../eras/honnoji_1582/media/rifts/02_sakamoto_2_normal.png`
- 正反向 prompt：**原圖 PNG 內嵌的 prompt**（節點 5、6，就是當初產生他的那句）
- 面具詞：`backend/data/global/rift_masks.json` level 5 的 `prompt`
- 去掉／加上的字：`backend/data/templates/render/rift_mask_insert.json` 的 `draw.drop`、`draw.add`、`draw.negative_add`（11-27 你核准的 draw 模式）
- 數值：`backend/data/global/facedetailer_ipadapters.json` 新增一個 `rift_3d` 區塊（下面），程式只讀它

```json
"rift_3d": {"ckpt": "animagine-xl-3.1.safetensors", "controlnet": "controlnet-depth-sdxl-1.0.safetensors",
            "cn_strength": 0.825, "cn_start": 0.0, "cn_end": 0.85,
            "ipa_weight": 0.8, "ipa_weight_type": "linear", "ipa_combine": "concat", "ipa_scaling": "V only",
            "denoise": 0.65, "cfg": 6.75, "steps": 30, "sampler": "dpmpp_2m", "scheduler": "karras", "seed": 42,
            "width": 832, "height": 1216, "pose": "REST"}
```

## 1. script/rift_3d_render.py（Blender，經 gpu_mgmt pyscript blender=true，ai-02/3）

```python
"""Render a rigged rift glb: RGBA picture + 16-bit depth, camera framed from the model's own bounding box.
blender -b -P rift_3d_render.py -- <glb> <out dir> <prefix> <action|REST> <frame> <width> <height>"""
import bpy, math, os, sys
from mathutils import Vector

glb, out, prefix, action, frame, W, H = sys.argv[sys.argv.index("--") + 1:][:7]      # all from the caller
bpy.ops.wm.read_factory_settings(use_empty=True)                                     # empty scene
bpy.ops.import_scene.gltf(filepath=glb)                                              # body + mask + armature
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
if action == "REST":                                                                 # A-pose the mask was fitted to
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
else:
    arm.animation_data.action = bpy.data.actions[action]                             # e.g. Walking_Armature
    bpy.context.scene.frame_set(int(frame))
bpy.context.view_layer.update()

sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'                                # the card gpu_mgmt gave us
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'; prefs.get_devices()
for d in prefs.devices:
    d.use = True
sc.render.resolution_x, sc.render.resolution_y = int(W), int(H)                      # same size as the rift pictures
sc.render.film_transparent = True                                                    # transparent background
sc.view_layers[0].use_pass_z = True                                                  # depth pass on

dg = bpy.context.evaluated_depsgraph_get(); pts = []                                 # posed vertices of every mesh
for o in bpy.data.objects:
    if o.type == 'MESH':
        e = o.evaluated_get(dg); me = e.to_mesh()
        pts += [o.matrix_world @ v.co for v in me.vertices]; e.to_mesh_clear()
lo = Vector([min(p[i] for p in pts) for i in range(3)])                              # bounding box of the model
hi = Vector([max(p[i] for p in pts) for i in range(3)])
c = (lo + hi) / 2

cam_data = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_data)
sc.collection.objects.link(cam); sc.camera = cam
cam_data.sensor_fit = 'VERTICAL'                                                     # fit the height exactly
half_v = cam_data.angle_y / 2                                                        # vertical half field of view
half_h = math.atan(math.tan(half_v) * int(W) / int(H))                               # horizontal half field of view
dist = max((hi.z - lo.z) / 2 / math.tan(half_v), (hi.x - lo.x) / 2 / math.tan(half_h))   # whole model fits
cam.location = Vector((c.x, lo.y - dist, c.z))                                       # in front (-Y), centred
cam.rotation_euler = (math.pi / 2, 0, 0)                                             # look along +Y

key = bpy.data.objects.new("key", bpy.data.lights.new("key", 'SUN'))                 # one sun from the camera side
sc.collection.objects.link(key); key.rotation_euler = cam.rotation_euler

near = min((p - cam.location).dot(Vector((0, 1, 0))) for p in pts)                   # depth range = the model itself
far = max((p - cam.location).dot(Vector((0, 1, 0))) for p in pts)
sc.use_nodes = True; t = sc.node_tree; t.nodes.clear()
rl = t.nodes.new('CompositorNodeRLayers'); comp = t.nodes.new('CompositorNodeComposite')
t.links.new(rl.outputs['Image'], comp.inputs['Image'])
mr = t.nodes.new('CompositorNodeMapRange')                                           # near = white, far = black
mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = near, far
mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
mr.use_clamp = True
fo = t.nodes.new('CompositorNodeOutputFile'); fo.base_path = out
fo.file_slots[0].path = f"{prefix}_depth_"; fo.format.file_format = 'PNG'
fo.format.color_mode = 'BW'; fo.format.color_depth = '16'
t.links.new(rl.outputs['Depth'], mr.inputs['Value']); t.links.new(mr.outputs['Value'], fo.inputs[0])

sc.render.filepath = os.path.join(out, f"{prefix}_rgba.png")
bpy.ops.render.render(write_still=True)                                              # picture + depth file
```

## 2. script/rift_3d_comfy.py（ComfyUI，經 gpu_mgmt comfyui_qimage，ai-02/2）

```python
"""3D render -> real rift: SDXL depth ControlNet locks pose + mask, IP-Adapter carries the rift's outfit from his 2D picture,
img2img from the 3D picture. Values from global/facedetailer_ipadapters.json "rift_3d"; prompts from the rift PNG + mask data.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_comfy.py <render rgba> <render depth> <rift png> <level> <out png> [scp target]"""
import base64, io, json, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs

rgba, depth, rift, level, out = sys.argv[1:6]
send = sys.argv[6] if len(sys.argv) > 6 else None
V = json.loads((ROOT / "backend/data/global/facedetailer_ipadapters.json").read_text())["facedetailer_ipadapters"][0]["rift_3d"]
MASKS = {m["level"]: m for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text())["rift_masks"]}
DRAW = json.loads((ROOT / "backend/data/templates/render/rift_mask_insert.json").read_text())["draw"]


def on_white(path):
    """RGBA picture on a white canvas, as base64 PNG (Meshy Q30: never let ComfyUI turn transparency black)."""
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, "#FFFFFF")
    buf = io.BytesIO(); Image.alpha_composite(bg, im).convert("RGB").save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


g0 = json.loads(Image.open(rift).info["prompt"])                                      # the graph that made this rift
pos = g0["5"]["inputs"]["text"].replace(DRAW["drop"], "") + DRAW["add"].format(mask=MASKS[int(level)]["prompt"])   # his words + the mask
neg = g0["6"]["inputs"]["text"] + DRAW["negative_add"]                                # his negative + not a cloth mask

graph = {
    "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": V["ckpt"]}},
    "2": {"class_type": "LoadImage", "inputs": {"image": "r3d_rgb.png"}},                # 3D picture on white
    "3": {"class_type": "LoadImage", "inputs": {"image": "r3d_depth.png"}},              # 3D depth
    "4": {"class_type": "LoadImage", "inputs": {"image": "r3d_ref.png"}},                # his 2D picture on white
    "5": {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter-plus_sdxl_vit-h.safetensors"}},
    "6": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"}},
    "7": {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["1", 0], "ipadapter": ["5", 0], "image": ["4", 0], "clip_vision": ["6", 0],
          "weight": V["ipa_weight"], "weight_type": V["ipa_weight_type"], "combine_embeds": V["ipa_combine"],
          "start_at": 0.0, "end_at": 1.0, "embeds_scaling": V["ipa_scaling"]}},           # outfit, hat, basket from his picture
    "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": pos}},
    "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": neg}},
    "10": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": V["controlnet"]}},
    "11": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["8", 0], "negative": ["9", 0], "control_net": ["10", 0],
           "image": ["3", 0], "strength": V["cn_strength"], "start_percent": V["cn_start"], "end_percent": V["cn_end"]}},   # pose + mask shape
    "12": {"class_type": "VAEEncode", "inputs": {"pixels": ["2", 0], "vae": ["1", 2]}},  # start from the 3D picture
    "13": {"class_type": "KSampler", "inputs": {"model": ["7", 0], "positive": ["11", 0], "negative": ["11", 1], "latent_image": ["12", 0],
           "seed": V["seed"], "steps": V["steps"], "cfg": V["cfg"], "sampler_name": V["sampler"], "scheduler": V["scheduler"],
           "denoise": V["denoise"]}},
    "14": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["1", 2]}},
    "15": {"class_type": "SaveImage", "inputs": {"images": ["14", 0], "filename_prefix": Path(out).stem}},
}
o = gpu_mgmt.run("comfyui_qimage", {"workflow": graph, "images": {"r3d_rgb.png": on_white(rgba), "r3d_ref.png": on_white(rift),
                 "r3d_depth.png": base64.b64encode(Path(depth).read_bytes()).decode()}}, 1800, gpu_id="ai-02/2")   # IPAdapter is on ai-02/2
Path(out).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))
print(f"job {o['job_id']} -> {out}", flush=True)
if send:
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", out, send], check=False)        # straight to the Mac
```

## 要你知道的

- prompt 裡 `mymaid25d` 是我們 Anima LoRA 的觸發字，SDXL 不認得，會當普通字；照原圖資料保留不刪。
- 3D 身體是 Meshy 的通用男性素體，比例不是他（他是胖、高）；體型主要靠 IP-Adapter 和 prompt 帶過來。
