"""Owner 11-27 "quality of masking is bad, redo it": the proven bandit mask recipe (memory bandit-mask-pipeline, owner OK
11-26) for every rift of an era. Per rift: (1) FaceSegment finds the face on his 2.5D normal picture; (2) keep the largest blob,
cut at the jaw; (3) crop the head, upscale to 1024, Qwen-Image-Edit-2511 repaints only the face (SetLatentNoiseMask) with
image 2 = mask_level_<level>.png; (4) only the face pixels go back onto the transparent 2.5D picture (hair, headwear, body,
alpha untouched). No 2.5D pass afterwards (owner exception 11-27). Edits on ai-02/0 only.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/era_rift_mask_hd.py <era.json> <normal 2.5D dir> <mask dir> <out dir> [nums]"""
import base64, concurrent.futures as cf, copy, io, json, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402  the only way to the GPUs

ERA, NORMAL, MASKS, OUT = (Path(a) for a in sys.argv[1:5]); OUT.mkdir(parents=True, exist_ok=True)
ONLY = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] != "all" else None   # e.g. "01,02,03"
PASTE = len(sys.argv) > 6 and sys.argv[6] in ("paste", "blend")
BLEND = len(sys.argv) > 6 and sys.argv[6] == "blend"                # put the real mask picture on the face, no redraw
GRAPH = json.loads((ROOT / "backend/data/templates/render/outfit_edit.json").read_text(encoding="utf-8"))["graph"]
LEVELS = {str(l["rank"]): l for l in json.loads((ROOT / "backend/data/figures/rift/templates/levels.json").read_text(encoding="utf-8"))["levels"]}
PARTS = ["Skin", "Nose", "Left-eye", "Right-eye", "Left-eyebrow", "Right-eyebrow", "Mouth", "Upper-lip", "Lower-lip"]   # as faceseg_test.py
era = json.loads(ERA.read_text(encoding="utf-8"))


def b64(im: Image.Image) -> str:
    buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()


def clean(mask: Image.Image) -> Image.Image:
    """As clean_faceseg.py: largest blob, holes filled, cut at the jaw, grown a little."""
    m = np.asarray(mask.convert("L")) > 127
    lab, n = ndimage.label(m)
    if n == 0:
        raise RuntimeError("no face found")
    face = lab == (1 + int(np.argmax(ndimage.sum(m, lab, range(1, n + 1)))))
    face = ndimage.binary_fill_holes(ndimage.binary_closing(face, iterations=3)); rows = face.sum(1); ys = np.nonzero(rows)[0]
    peak = ys.min() + int(np.argmax(rows[ys.min():ys.max() + 1]))
    cut = next((y for y in range(peak, ys.max() + 1) if rows[y] < 0.6 * rows[peak]), ys.max() + 1); face[cut:] = False
    return Image.fromarray((face * 255).astype("uint8")).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.5))


def one(t):
    i, r = t
    base = f"rift_{i + 1:02d}_{r['site']}_{r['event_no']}"
    name = f"{base}_battle_suit.png"
    if ONLY and f"{i + 1:02d}" not in ONLY:
        return name, "skip"
    if (OUT / name).exists():
        return name, "exists"
    src = NORMAL / f"{base}_normal.png"
    if not src.exists():
        return name, "沒有便服圖"
    full = Image.open(src).convert("RGBA"); W, H = full.size
    white = Image.new("RGBA", full.size, "white"); white.alpha_composite(full); rgb = white.convert("RGB")
    try:
        g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fs_{base}.png"}},     # 1. FaceSegment
             "2": {"class_type": "FaceSegment", "inputs": {"images": ["1", 0], **{p: True for p in PARTS}, "process_res": 1216,
                   "mask_blur": 0, "mask_offset": 0, "invert_output": False, "unload_model": False, "background": "Alpha",
                   "background_color": "#222222"}},
             "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 2], "filename_prefix": f"fs_{base}"}}}
        out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {f"fs_{base}.png": b64(rgb)}}, 1800, gpu_id="ai-02/0")
        fm = clean(Image.open(io.BytesIO(gpu_mgmt.fetch(out["files"][0]["url"]))))                 # 2. face only
        ys, xs = np.nonzero(np.asarray(fm) > 20)
        cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2; side = int(max(np.ptp(xs), np.ptp(ys)) * 2.2)
        x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2); box = (x0, y0, min(W, x0 + side), min(H, y0 + side))
        head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
        if PASTE:                                                    # the owner's own mask picture, scaled onto the face
            mk = Image.open(MASKS / f"mask_level_{r['level']}.png").convert("RGBA"); mk = mk.crop(mk.getchannel("A").getbbox())
            fh = int((ys.max() - ys.min()) * 1.25); fw = int(mk.width * fh / mk.height)
            fw = max(fw, int((xs.max() - xs.min()) * 1.15)); fh = int(mk.height * fw / mk.width)   # covers brow to chin, cheek to cheek
            mk = mk.resize((fw, fh), Image.LANCZOS)
            top = int(ys.max() + fh * 0.04) - fh                    # lower edge just under the chin
            res = full.copy(); res.alpha_composite(mk, (int(cx - fw / 2), top))
            if not BLEND:
                res.save(OUT / name); return name, "ok"
            mm = Image.new("L", full.size, 0); mm.paste(mk.getchannel("A"), (int(cx - fw / 2), top))   # where the mask now is
            mm = mm.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(3))
            fm = mm; rgb_w = Image.new("RGBA", full.size, "white"); rgb_w.alpha_composite(res); rgb = rgb_w.convert("RGB")
            ys, xs = np.nonzero(np.asarray(fm) > 20); cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
            side = int(max(np.ptp(xs), np.ptp(ys)) * 1.8); x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2)
            box = (x0, y0, min(W, x0 + side), min(H, y0 + side)); full = res
            head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
        lv = LEVELS[str(r["level"])]
        g = copy.deepcopy(GRAPH)                                                                     # 3. repaint the face
        for n in g.values():
            n.pop("_note", None)
        g["21"]["inputs"]["image"], g["22"]["inputs"]["image"] = f"hd_{base}.png", f"mask_{r['level']}.png"
        g["5"]["inputs"]["prompt"] = (f"The person in image 1 is wearing exactly the mask shown in image 2: {lv['en']}. "
            "The mask covers the whole face from under the hair or headwear down to the chin and from cheek to cheek, so no skin of "
            "the face shows. The mask has a clean outline all around its edge and its lower edge sits just below the chin with a soft "
            "shadow on the neck. Crisp clean lines and the same 2.5D anime rendering quality as image 1. "
            "Everything outside the face stays exactly as in image 1.")                             # bandit wording, mask words from levels.json
        g["40"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}}
        g["41"] = {"class_type": "LoadImageMask", "inputs": {"image": f"hd_{base}_m.png", "channel": "red"}}
        g["42"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["40", 0], "mask": ["41", 0]}}
        g["8"]["inputs"]["latent_image"] = ["42", 0]; del g["7"]
        if BLEND:
            g["8"]["inputs"]["denoise"] = 0.5                        # keep the pasted mask design, fit its shading to the face
        if BLEND: g["8"]["inputs"]["denoise"] = 0.5                     # keep the pasted mask design, fit its shading to the face
        g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1); g["10"]["inputs"]["filename_prefix"] = f"hd_{base}"
        mask_png = (MASKS / f"mask_level_{r['level']}.png").read_bytes()
        out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {f"hd_{base}.png": b64(head), f"hd_{base}_m.png": b64(hm.convert("RGB")),
                                                                       f"mask_{r['level']}.png": base64.b64encode(mask_png).decode()}},
                           1800, gpu_id="ai-02/0")
        new = Image.open(io.BytesIO(gpu_mgmt.fetch(out["files"][0]["url"]))).convert("RGB")
        new.save(OUT / f"_head_{base}.png")
        back = new.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)                        # 4. face pixels only
        pm = fm.crop(box).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1.0))
        res = full.copy(); patch = back.convert("RGBA"); patch.putalpha(pm if not BLEND else fm.crop(box))
        res.alpha_composite(patch, box[:2]); res.save(OUT / name)
        return name, "ok"
    except Exception as e:  # noqa: BLE001
        return name, f"失敗 {type(e).__name__} {getattr(e, 'reason', '')} {str(e)[:120]}"


with cf.ThreadPoolExecutor(max_workers=3) as ex:
    for name, st in ex.map(one, enumerate(era["universe"]["rift"]["list"])):
        if st != "skip":
            print(name, st, flush=True)
