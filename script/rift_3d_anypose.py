"""AnyPose (owner 11-27): the rift in image 1 takes the pose of the 3D render in image 2. Model, card and prompt =
pose_edit_probe.json "anypose"; image 1 placed as era_pose_probe.py way_a (grey card, edit_scale, room on top).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_anypose.py <rift png> <3D pose png> <out png>"""
import base64, io, json, random, sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rift_3d_skel import openpose_image                                               # noqa: E402

rift, pose, out = sys.argv[1:4]
TPL = json.loads((ROOT / "backend/data/templates/render/pose_edit_probe.json").read_text())   # anypose, edit_scale
G = json.loads((ROOT / "backend/data/templates/render/outfit_edit.json").read_text())["graph"]   # the 2511 edit graph
AP = TPL["anypose"]


def b64(im):
    """PIL picture -> base64 PNG for gpu_mgmt."""
    b = io.BytesIO(); im.convert("RGB").save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()


im = Image.open(rift).convert("RGBA")                                                 # image 1: him, dressed, mask on
bg = Image.new("RGBA", im.size, (230, 230, 232, 255))                                 # grey card, as way_a
sc = TPL["edit_scale"]; sm = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
bg.alpha_composite(sm, ((im.width - sm.width) // 2, im.height - sm.height - (im.height - sm.height) // 5))
if pose.endswith(".json"):                                                            # image 2: skeleton from the 3D rig (as era_pose_probe ap25)
    p = openpose_image(pose)
else:                                                                                 # or a picture on white
    p = Image.open(pose).convert("RGBA"); p = Image.alpha_composite(Image.new("RGBA", p.size, "#FFFFFF"), p)

for n in G.values():
    n.pop("_note", None)
G["1"]["inputs"]["unet_name"] = AP["unet"]                                            # AnyPose merged model
G["21"]["inputs"]["image"], G["22"]["inputs"]["image"] = "ap_person.png", "ap_pose.png"
G["5"]["inputs"]["prompt"] = AP["prompt"]                                             # model card prompt
G["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)
for k, src in (("31", "5"), ("32", "6")):                                             # 2511 reference method
    G[k] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": [src, 0], "reference_latents_method": "index_timestep_zero"}}
G["8"]["inputs"]["positive"], G["8"]["inputs"]["negative"] = ["31", 0], ["32", 0]
G["10"]["inputs"]["filename_prefix"] = Path(out).stem
o = gpu_mgmt.run("comfyui_edit", {"workflow": G, "images": {"ap_person.png": b64(bg), "ap_pose.png": b64(p)}}, 1800, gpu_id=AP["gpu_id"])
Path(out).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"])); print("job", o["job_id"], out, flush=True)
