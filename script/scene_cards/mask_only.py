"""Owner 2026-11-26 "do it now": a clean mask reference: Qwen-Image-Edit-2511 takes the old mask crop (old_mask_ref.png) and
draws only the mask, front view, on plain white, no person/hair/hat. Through gpu_mgmt. Args: bandits_dir seed."""
import base64, copy, json, shutil, sys
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B, SEED = Path(sys.argv[1]), int(sys.argv[2]); INP = Path.home() / "dev/ComfyUI/input"
src = INP / "mask_only_src.png"; shutil.copyfile(B / "old_mask_ref.png", src)
try:
    g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    g["21"]["inputs"]["image"] = src.name; del g["22"]
    for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["5"]["inputs"]["prompt"] = ("Show only the mask from image 1 as a single object: the angular white full-face mask with faceted cheeks, narrow "
        "upward-slanted eye slits with a faint blue glow, the thin gold crack from the forehead down through the right eye and the thin mouth line. "
        "Front view, centred, filling most of the picture, on a plain pure white background. No person, no hair, no hat, no clothes, no strings.")
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1024, 1024
    g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "mask_only"
    out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 1800)
    (B / "mask_only_ref.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print("mask_only_ref.png ok", flush=True)
finally:
    src.unlink(missing_ok=True)
