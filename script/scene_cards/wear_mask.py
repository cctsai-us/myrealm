"""Owner 2026-11-26 "have the figure wear the mask, not just overlay it": edit only a head crop at high resolution so the
person really wears the mask (follows the face, cord behind the head, under the hood/headband, hair in front of its edges,
shading matches), then put the crop back with a feathered border; body and framing stay untouched.
Qwen-Image-Edit-2511 through gpu_mgmt (image 1 = head crop, image 2 = mask_only_ref.png). Args: bandits_dir id x0 y0 size seed"""
import base64, copy, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B, BID = Path(sys.argv[1]), sys.argv[2]; x0, y0, S, SEED = map(int, sys.argv[3:7]); INP = Path.home() / "dev/ComfyUI/input"
im = Image.open(B / f"{BID}_nomask.png").convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
box = (x0, y0, x0 + S, y0 + S); crop = bg.convert("RGB").crop(box).resize((1024, 1024), Image.LANCZOS)
src = INP / f"wear_{BID}_head.png"; crop.save(src)
PROMPT = ("The person in image 1 is wearing the mask from image 2 (take only the mask from image 2). The mask sits on the face and follows "
          "its shape and angle, held by a thin dark cord that goes around the head and disappears under the hair. Hair strands and bangs fall "
          "naturally in front of the mask's edges. Any headband, hood or hat stays exactly as in image 1 and is worn over and around the mask: "
          "a hood frames the mask, a headband sits above it. The mask's shading and shadows match the lighting of image 1. Keep the hair colour, "
          "length and style, the headwear, the neck and clothes exactly as in image 1. Same framing, same size, do not zoom or move anything.")
try:
    g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    g["21"]["inputs"]["image"] = src.name; g["22"]["inputs"]["image"] = "wear_mask_ref.png"
    g["5"]["inputs"]["prompt"] = PROMPT; g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = 1024
    g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = f"wear_{BID}"
    out = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {
        "wear_mask_ref.png": base64.b64encode((B / "mask_only_ref.png").read_bytes()).decode()}}, 3600)
    head = Image.open(__import__("io").BytesIO(base64.b64decode(out["files"][0]["b64"]))).convert("RGB").resize((S, S), Image.LANCZOS)
    head.save(B / f"{BID}_wear_head.png")
    feather = Image.new("L", (S, S), 0); feather.paste(255, (24, 24, S - 24, S - 24)); feather = feather.filter(ImageFilter.GaussianBlur(10))
    edges = [i for i in range(4) if box[i] in (0,) or (i == 2 and box[2] >= im.width)]   # crop touching the picture edge: no fade there
    f = np.asarray(feather).copy()
    if y0 == 0: f[:S // 2] = np.maximum(f[:S // 2], np.asarray(feather)[S // 2][None, :])
    feather = Image.fromarray(f)
    full = bg.convert("RGB").copy(); full.paste(head, box[:2], feather)
    full.save(B / f"{BID}_wear_white.png"); print(BID, "wear ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(BID, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
finally:
    src.unlink(missing_ok=True)
