"""Rift battle picture = his 2.5D normal with ONLY the face repainted by Anima + mymaid25d + riftmask LoRA (proposal v001 §4).
Pixels outside the face mask are copied from the normal picture and checked to be identical."""
import base64, copy, io, json, random, sys                               # standard library
from pathlib import Path                                                 # paths
import numpy as np                                                       # mask maths
from PIL import Image, ImageFilter                                       # images
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                            # noqa: E402  the only way to the GPUs
import os, httpx                                                         # admin API call
from scipy import ndimage                                                # face blob clean-up
PARTS = ["Skin", "Nose", "Left-eye", "Right-eye", "Left-eyebrow", "Right-eyebrow", "Mouth", "Upper-lip", "Lower-lip"]   # face parts (as era_rift_mask_hd.py)
def b64(im): buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()   # picture -> base64
def setting(key):                                                        # as era_gen_media.py: a setting through the admin API
    r = httpx.get(f"http://localhost:4800/api/v1/admin/settings/{key}", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
    r.raise_for_status(); return r.json()["value"]
def clean(mask):                                                         # as clean_faceseg.py: largest blob, holes filled, cut at the jaw
    m = np.asarray(mask.convert("L")) > 127; lab, k = ndimage.label(m)
    if k == 0: raise RuntimeError("no face found")
    face = ndimage.binary_fill_holes(ndimage.binary_closing(lab == 1 + int(np.argmax(ndimage.sum(m, lab, range(1, k + 1)))), iterations=3))
    rows = face.sum(1); ys = np.nonzero(rows)[0]; peak = ys.min() + int(np.argmax(rows[ys.min():ys.max() + 1]))
    face[next((y for y in range(peak, ys.max() + 1) if rows[y] < 0.6 * rows[peak]), ys.max() + 1):] = False
    return Image.fromarray((face * 255).astype("uint8"))
ERA, NORMAL, MASKS, OUT, LORA, STR = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5], float(sys.argv[6])
ONLY = set(sys.argv[7].split(",")) if len(sys.argv) > 7 else None        # e.g. "01,03,06,10,25"
OUT.mkdir(parents=True, exist_ok=True)
G = json.loads((ROOT / "backend/data/templates/render/new_maid.json").read_text())["graph"]   # approved Anima graph
LV = {str(l["rank"]): l for l in json.loads((ROOT / "backend/data/figures/rift/templates/levels.json").read_text())["levels"]}
NAME = {p.stem.split("_")[1]: p.stem.split("_")[2] for p in (MASKS / "views").glob("mask_*.png")}   # level -> trigger name
NEG = setting("new_maid_negative")                                       # the same negative words as every maid (admin setting)
for i, r in enumerate(json.loads(Path(ERA).read_text())["universe"]["rift"]["list"]):
    n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
    if ONLY and n not in ONLY: continue                                  # only the asked rifts
    full = Image.open(NORMAL / f"{base}_normal.png").convert("RGBA"); W, H = full.size
    rgb = Image.alpha_composite(Image.new("RGBA", full.size, "white"), full).convert("RGB")   # white behind for the models
    fs = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fs_{base}.png"}},             # 1. FaceSegment finds the face
          "2": {"class_type": "FaceSegment", "inputs": {"images": ["1", 0], **{p: True for p in PARTS}, "process_res": 1216, "mask_blur": 0,
                "mask_offset": 0, "invert_output": False, "unload_model": False, "background": "Alpha", "background_color": "#222222"}},
          "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 2], "filename_prefix": f"fs_{base}"}}}
    o = gpu_mgmt.run("comfyui_edit", {"workflow": fs, "images": {f"fs_{base}.png": b64(rgb)}}, 1800, gpu_id="ai-02/0")
    fm = clean(Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))))
    ys, xs = np.nonzero(np.asarray(fm) > 20); top = full.getchannel("A").getbbox()[1]
    if ys.min() > top + (H - top) * 0.25: print(n, "找不到臉（偵測在頭部以下），跳過"); continue   # no wrong placement this time
    fm = fm.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(4))   # grow to brow, cheeks, under the chin
    ys, xs = np.nonzero(np.asarray(fm) > 20); cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
    s = int(max(np.ptp(xs), np.ptp(ys)) * 2.0); box = (max(0, cx - s // 2), max(0, cy - s // 2), min(W, cx + s // 2), min(H, cy + s // 2))
    g = copy.deepcopy(G)                                                 # 2. Anima inpaint of the face only, head at 1024
    g["11"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": LORA, "strength_model": STR}}
    g["8"]["inputs"]["model"] = ["11", 0]
    g["5"]["inputs"]["text"] = f"mymaid25d, riftmask_{NAME[str(r['level'])]}, wearing a {LV[str(r['level'])]['en']}, the mask covers the whole face, head close-up"
    g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1); g["10"]["inputs"]["filename_prefix"] = f"rm_{base}"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"h_{base}.png"}}
    g["21"] = {"class_type": "LoadImageMask", "inputs": {"image": f"m_{base}.png", "channel": "red"}}
    g["22"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["22", 0], "mask": ["21", 0]}}
    g["8"]["inputs"]["latent_image"] = ["23", 0]; del g["7"]
    head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f"h_{base}.png": b64(head), f"m_{base}.png": b64(hm.convert("RGB"))}}, 1800, gpu_id="ai-02/2")
    new = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    res = full.copy(); new.putalpha(fm.crop(box)); res.alpha_composite(new, box[:2])  # 3. only the mask area goes back
    out = np.asarray(fm) == 0                                            # 4. outside the mask must be byte-identical
    same = (np.asarray(res)[out] == np.asarray(full)[out]).all()
    res.save(OUT / f"{base}_battle_suit.png"); print(n, "ok" if same else "遮罩外有差異！", flush=True)
