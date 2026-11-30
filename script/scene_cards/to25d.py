"""Owner 2026-11-26 "WHERE IS MY 2.5D": Qwen-Image-Edit output comes out flat anime. Re-render it in our 2.5D look the same way as
the 100 maids: Anima merge + mymaid25d_anima_c_e3 @0.5 (templates/render/new_maid.json), as img2img from the edited picture
(denoise 0.55 keeps pose, outfit and face layout), then RMBG-2.0. kind comfyui_anima, sent once. Args: in_png out_png prompt seed"""
import base64, copy, io, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
SRC, OUT, PROMPT, SEED = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
im = Image.open(SRC).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); buf = io.BytesIO(); bg.convert("RGB").resize((832, 1216)).save(buf, "PNG")
g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/new_maid.json").read_text())["graph"])
for n in g.values(): n.pop("_note", None)
g["5"]["inputs"]["text"] = f"mymaid25d, {PROMPT}, full body, standing, front view, white background, 2.5D semi-realistic anime illustration"
g["6"]["inputs"]["text"] = "lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, flat colors, multiple people"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"to25d_{SEED}.png"}}
g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "to25d"
g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
           "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
g["10"]["inputs"]["images"] = ["30", 0]
try:
    out = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f"to25d_{SEED}.png": base64.b64encode(buf.getvalue()).decode()}}, 1800)
    OUT.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(OUT.name, "ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(OUT.name, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
