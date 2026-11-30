"""Owner 2026-11-26 "wear the mask, not overlay": repaint only the face area of the full picture (latent noise mask), so hair,
bangs, headband and hood around the face stay exactly as drawn and the mask is drawn under them, with the picture's own
lighting. Qwen-Image-Edit-2511 (image 1 = full picture, image 2 = mask_only_ref.png) + SetLatentNoiseMask + ImageCompositeMasked
(outside the face = original pixels) + RMBG-2.0. Through gpu_mgmt with the pictures attached. Args: bandits_dir id face_mask.png seed"""
import base64, copy, io, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B, BID, FM, SEED = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), int(sys.argv[4])
im = Image.open(B / f"{BID}_nomask.png").convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
buf = io.BytesIO(); bg.convert("RGB").save(buf, "PNG")
b64 = lambda p: base64.b64encode(p.read_bytes()).decode()            # noqa: E731
names = {"src": f"inp_{BID}_{SEED}.png", "ref": "inp_mask_cut_ref.png", "fm": f"inp_{BID}_{SEED}_fm.png"}
g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
for n in g.values(): n.pop("_note", None)
g["21"]["inputs"]["image"] = names["src"]; g["22"]["inputs"]["image"] = names["ref"]
g["5"]["inputs"]["prompt"] = ("The person in image 1 is wearing exactly the mask shown in image 2: the same smooth flat white mask with no sculpted nose or cheekbones, the same narrow slanted eye slits with blue glow, the same thin straight mouth line, and the same gold crack running from the top edge down through the right eye to the lower cheek. The mask is tall enough that its top edge goes up under the headband: no forehead skin between the headband and the mask. Take only the mask from image 2. The mask covers "
    "the whole face, follows the face's shape and angle, sits under the bangs, hair, headband or hood exactly as they are in image 1, and its "
    "shading matches the lighting of image 1. The mask is white like image 2, its top edge is tucked under the headband or hair with no skin showing above it, and the thin gold crack from image 2 is clearly visible. No facial features visible. Everything else stays exactly as in image 1.")
g["40"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}}                  # start from the picture itself
g["41"] = {"class_type": "LoadImageMask", "inputs": {"image": names["fm"], "channel": "red"}}            # white = the face
g["42"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["40", 0], "mask": ["41", 0]}}      # repaint only there
g["8"]["inputs"]["latent_image"] = ["42", 0]; del g["7"]
g["43"] = {"class_type": "ImageCompositeMasked", "inputs": {"destination": ["21", 0], "source": ["9", 0], "x": 0, "y": 0,
           "resize_source": False, "mask": ["41", 0]}}                                                   # outside the face: original pixels
g["30"] = {"class_type": "RMBG", "inputs": {"image": ["43", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0,
           "mask_offset": 0, "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
g["10"]["inputs"]["images"] = ["30", 0]; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = f"inp_{BID}"
try:
    out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {names["src"]: base64.b64encode(buf.getvalue()).decode(),
                                          names["ref"]: b64(B / "mask_cut_ref.png"), names["fm"]: b64(FM)}}, 3600)
    (B / f"{BID}_wear_{SEED}.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print(BID, SEED, "wear ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(BID, SEED, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
