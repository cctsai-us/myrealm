"""Qwen-Image-Edit-2511: image 1 = 3D render (pose + mask), image 2 = the rift's 2D picture (outfit, face, colours).
Graph = templates/render/outfit_edit.json (the approved 2511 lightning graph); prompt = rift_3d.qwen_prompt (Meshy 11-28).
Writes <out dir>/<name>.png and <out dir>/prompts.json (his own prompt, for era_25d.py).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_qwen.py <render rgba> <rift png> <out dir> <name> [denoise: start from the 3D picture]"""
import base64, io, json, random, sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs

render, rift, out_dir, name = sys.argv[1:5]                                           # 3D picture, his picture, output
den = float(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] != "-" else None                              # owner 11-29 poses: start from the 3D picture, not an empty canvas
V = json.loads((ROOT / "backend/data/global/facedetailer_ipadapters.json").read_text())["facedetailer_ipadapters"][0]["rift_3d"]
G = json.loads((ROOT / "backend/data/templates/render/outfit_edit.json").read_text())["graph"]


def on_white(p):
    """Transparency -> white (Meshy Q30), as base64 PNG."""
    im = Image.open(p).convert("RGBA"); im = Image.alpha_composite(Image.new("RGBA", im.size, "#FFFFFF"), im).convert("RGB")
    b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()


for n in G.values():
    n.pop("_note", None)
G["21"]["inputs"]["image"], G["22"]["inputs"]["image"] = "q_pose.png", "q_ref.png"  # image 1 = 3D, image 2 = his picture
_k = sys.argv[6] if len(sys.argv) > 6 else "qwen_prompt"                              # Meshy's instruction (or a test key, "a.b" = nested)
G["5"]["inputs"]["prompt"] = V[_k.split(".")[0]][_k.split(".")[1]] if "." in _k else V[_k]
swap = len(sys.argv) > 7 and sys.argv[7] == "swap"                                    # image 1 = his picture, image 2 = the pose
only = len(sys.argv) > 7 and sys.argv[7] == "only"                                    # his picture alone, pose from the words
if only:
    for k in ("5", "6"):
        G[k]["inputs"].pop("image2", None)
    G.pop("22")
if len(sys.argv) > 8:                                                                 # test: another 2511 merge already on disk
    G["1"]["inputs"]["unet_name"] = sys.argv[8]
G["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)
for k, src in (("31", "5"), ("32", "6")):                                             # 2511 reference method, as era_rift_mask_insert.py
    G[k] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": [src, 0], "reference_latents_method": "index_timestep_zero"}}
G["8"]["inputs"]["positive"], G["8"]["inputs"]["negative"] = ["31", 0], ["32", 0]
G["10"]["inputs"]["filename_prefix"] = name
if den is not None:                                                                   # the 3D picture's pose stays in the latent
    G["41"] = {"class_type": "ImageScale", "inputs": {"image": ["21", 0], "upscale_method": "lanczos", "width": G["7"]["inputs"]["width"],
               "height": G["7"]["inputs"]["height"], "crop": "center"}}
    G["42"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["41", 0], "vae": ["3", 0]}}
    G["8"]["inputs"]["latent_image"] = ["42", 0]; G["8"]["inputs"]["denoise"] = den
imgs = {"q_pose.png": on_white(rift)} if only else {"q_pose.png": on_white(rift), "q_ref.png": on_white(render)} if swap else {"q_pose.png": on_white(render), "q_ref.png": on_white(rift)}
o = gpu_mgmt.run("comfyui_edit", {"workflow": G, "images": imgs},
                 1800, gpu_id="ai-02/0")                                              # edits card
out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
(out / f"{name}.png").write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))
_g = json.loads(Image.open(rift).info.get("prompt", "{}"))                            # his own prompt, for the 2.5D pass
prompt = _g.get("5", {}).get("inputs", {}).get("text") or next((r["prompt"] for r in json.loads((Path(rift).parent / "prompts.json").read_text()) if r["file"] == Path(rift).name), "") if (Path(rift).parent / "prompts.json").exists() else _g.get("5", {}).get("inputs", {}).get("text", "")
pj = out / "prompts.json"; rows = json.loads(pj.read_text()) if pj.exists() else []
rows = [r for r in rows if r["file"] != f"{name}.png"] + [{"file": f"{name}.png", "prompt": prompt}]
pj.write_text(json.dumps(rows, ensure_ascii=False, indent=1)); print("job", o["job_id"], name, flush=True)
