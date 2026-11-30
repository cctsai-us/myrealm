"""Owner 2026-11-26 "I TOLD YOU THE BATTLE SUIT": the maid must fight in the stage's battle suit (Atago, 1582), not her maid
uniform. Qwen-Image-Edit-2511 (kind comfyui_edit) on her approved uniform picture: same face/hair, new suit, RMBG; one job,
sent once (no resend: on "unreachable" the client GETs nothing new, it just reports). Args: maid_png out_dir"""
import base64, copy, io, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
im = Image.open(SRC).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
buf = io.BytesIO(); bg.convert("RGB").save(buf, "PNG")
g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
for n in g.values(): n.pop("_note", None)
g["21"]["inputs"]["image"] = "suit_src.png"; del g["22"]
for n in ("5", "6"): g[n]["inputs"].pop("image2")
g["5"]["inputs"]["prompt"] = ("Dress the woman in image 1 in a Sengoku-period (1582 Japan) female shrine guard battle outfit: a white kosode top with "
    "sleeves tied back by a red tasuki cord, a dark indigo hakama to the ankles, black lacquered forearm guards, a white hachimaki headband, "
    "white tabi and straw zori sandals. Fully covered and modest. Keep her face, hair, hairstyle, body, pose, the white background and the art "
    "style exactly the same. Full body from head to feet.")
g["8"]["inputs"]["seed"] = 1582901; g["10"]["inputs"]["filename_prefix"] = "suit_atago"
g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0,
           "mask_offset": 0, "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
g["10"]["inputs"]["images"] = ["30", 0]
try:
    out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {"suit_src.png": base64.b64encode(buf.getvalue()).decode()}}, 1800)
    (OUT / "maid_suit_atago.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print("suit ok", flush=True)
except Exception as e:  # noqa: BLE001
    print("suit failed", type(e).__name__, getattr(e, "reason", ""), flush=True)
