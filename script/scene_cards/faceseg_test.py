"""Probe (owner "OK" to the face-parsing model): does FaceSegment (RMBG plugin, segformer_face) find the face area automatically
on our full-body bandit pictures? Face skin + nose + eyes + brows + mouth + lips, no hair/neck/ears. One job per picture,
kind comfyui_edit, sent once. Saves the mask picture. Args: bandits_dir ids..."""
import base64, io, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B = Path(sys.argv[1])
PARTS = ["Skin", "Nose", "Left-eye", "Right-eye", "Left-eyebrow", "Right-eyebrow", "Mouth", "Upper-lip", "Lower-lip"]
def one(bid):
    im = Image.open(B / f"{bid}_nomask.png").convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
    buf = io.BytesIO(); bg.convert("RGB").save(buf, "PNG"); name = f"fseg_{bid}.png"
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": name}},
         "2": {"class_type": "FaceSegment", "inputs": {"images": ["1", 0], **{p: True for p in PARTS}, "process_res": 1216, "mask_blur": 0,
               "mask_offset": 0, "invert_output": False, "unload_model": False, "background": "Alpha", "background_color": "#222222"}},
         "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 2], "filename_prefix": f"fseg_{bid}"}}}
    try:
        out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {name: base64.b64encode(buf.getvalue()).decode()}}, 900)
        (B / f"fseg_{bid}.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print(bid, "fseg ok", flush=True)
    except Exception as e:  # noqa: BLE001
        print(bid, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
with ThreadPoolExecutor(3) as ex:
    list(ex.map(one, sys.argv[2:]))
print("DONE", flush=True)
