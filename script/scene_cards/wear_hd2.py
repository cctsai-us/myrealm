"""Owner 2026-11-26 "THE MASK IS TRASH": at full-body size the face is ~100 px, so the mask came out blurry and pasted-looking.
Now: crop the head, upscale to 1024, repaint only the face (automatic FaceSegment mask, latent noise mask) with Qwen-Image-Edit-2511
(kind comfyui_edit; image 2 = the real old mask cut from the Atago picture), then scale the head back and put only the face pixels
back into the full picture. Hair, headwear, body and framing stay untouched. Sent once, no resend. Args: bandits_dir id face_mask seed"""
import base64, copy, io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
import os, time, httpx
def run_pinned(kind, payload, gpu_id, wait_s):                       # POST once with gpu_id, then poll that same job
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": kind, "gpu_id": gpu_id, "input": payload}, headers=h, timeout=60).raise_for_status().json()["id"]
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try:
            j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError:                                      # API restarting: ask again for the same job
            time.sleep(5); continue
        if j["status"] == "done": return j["output"]
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")
B, BID, FM, SEED, GPU = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
full = Image.open(B / f"{BID}_nomask.png").convert("RGBA"); W, H = full.size
white = Image.new("RGBA", full.size, "white"); white.alpha_composite(full); rgb = white.convert("RGB")
fm = Image.open(FM).convert("L").filter(ImageFilter.MaxFilter(13)); ys, xs = np.nonzero(np.asarray(fm) > 20)
cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2; side = int(max(xs.ptp(), ys.ptp()) * 2.2)   # head with some hair around
x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2); box = (x0, y0, min(W, x0 + side), min(H, y0 + side))
head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
enc = lambda im: (lambda b: (im.save(b, "PNG"), base64.b64encode(b.getvalue()).decode())[1])(io.BytesIO())   # noqa: E731
g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
for n in g.values(): n.pop("_note", None)
g["21"]["inputs"]["image"] = f"hd_{BID}_{SEED}.png"; g["22"]["inputs"]["image"] = "hd_mask_ref.png"
g["5"]["inputs"]["prompt"] = ("The person in image 1 is wearing exactly the mask shown in image 2: the same smooth flat white mask with no sculpted "
    "nose or cheekbones, the same narrow slanted eye slits with a faint blue glow, the same thin straight mouth line, and the same thin gold crack "
    "from the top edge down through the right eye to the lower cheek. The mask covers the whole face from under the hair or headband down to the "
    "chin and from cheek to cheek, so no skin of the face shows. The mask has a clean dark outline all around its edge and its lower edge sits just below the chin with a soft shadow on the neck. Crisp clean lines and the same 2.5D anime rendering quality as image 1. "
    "Everything outside the face stays exactly as in image 1.")
g["40"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}}
g["41"] = {"class_type": "LoadImageMask", "inputs": {"image": f"hd_{BID}_{SEED}_m.png", "channel": "red"}}
g["42"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["40", 0], "mask": ["41", 0]}}
g["8"]["inputs"]["latent_image"] = ["42", 0]; del g["7"]; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = f"hd_{BID}"
try:
    out = run_pinned("comfyui_edit", {"workflow": g, "images": {f"hd_{BID}_{SEED}.png": enc(head), f"hd_{BID}_{SEED}_m.png": enc(hm.convert("RGB")),
                                         "hd_mask_ref.png": base64.b64encode((B / "mask_cut_ref.png").read_bytes()).decode()}}, GPU, 1800)
    new = Image.open(io.BytesIO(base64.b64decode(out["files"][0]["b64"]))).convert("RGB")
    new.save(B / f"{BID}_hd_head_{SEED}.png")
    back = new.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    paste_m = fm.crop(box).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1.0))   # only the face goes back
    res = full.copy(); patch = back.convert("RGBA"); res.paste(patch, box[:2], paste_m)
    res.save(B / f"{BID}_hd2_{SEED}.png"); print(BID, SEED, "hd ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(BID, SEED, "failed", type(e).__name__, getattr(e, "reason", ""), str(e)[:300], flush=True)
