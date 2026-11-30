"""Rift battle picture with Insert Anything (owner OK 11-27 test; FLUX.1-Fill-dev + Redux + insert-anything LoRA, ComfyUI node
InsertAnything-ComfyUI-official on ai-02/2, kind comfyui_qimage = owner choice A). Per rift: ADetailer default (YOLO face_yolov8m box, ai-02/2) gives
the face area to fill; the reference = mask_level_<level>.png and its
alpha; the official workflow (768 crop, 28 steps, guidance 30) inserts the mask; only the oval goes back onto the 2.5D picture and
everything outside it is checked to be byte-identical.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/era_rift_mask_insert.py <era.json> <normal dir> <mask dir> <out dir> [nums]"""
import base64, io, json, random, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                            # noqa: E402  the only way to the GPUs

ERA, NORMAL, MASKS, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
ONLY = set(sys.argv[5].split(",")) if len(sys.argv) > 5 else None
OUT.mkdir(parents=True, exist_ok=True)
TXT = json.loads((ROOT / "backend/data/templates/render/rift_mask_insert.json").read_text(encoding="utf-8"))   # prompt text (data)
MASK_ONLY = len(sys.argv) > 6 and sys.argv[6] == "mask_only"           # check the face areas first, no Insert Anything
SEND = sys.argv[7] if len(sys.argv) > 7 else None                      # scp target for each result, e.g. ms:~/Downloads/rift_masks/


def b64(im):
    buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()


def face_mask(rgb, base):
    """ADetailer default inpaint area: the YOLO face box (face_yolov8m) as the mask, whole face incl. forehead. Node defaults."""
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fd_{base}.png"}},                       # her picture on white
         "2": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": "bbox/face_yolov8m.pt"}},   # face detector
         "4": {"class_type": "BboxDetectorSEGS", "inputs": {"bbox_detector": ["2", 0], "image": ["1", 0], "threshold": 0.5,
               "dilation": 0, "crop_factor": 3.0, "drop_size": 10, "labels": "all"}},                       # face boxes
         "6": {"class_type": "SegsToCombinedMask", "inputs": {"segs": ["4", 0]}},                          # the face box as a mask
         "8": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 0]}},                                 # mask -> picture
         "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": f"fd_{base}"}}}  # saved
    o = gpu_mgmt.run("comfyui_qimage", {"workflow": g, "images": {f"fd_{base}.png": b64(rgb)}}, 1800, gpu_id="ai-02/2")   # ADetailer nodes: ai-02/2
    return Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("L")                     # white = face


def mask_outline(rgb, new_rgb, base):
    """SAM (box prompt = the face box found on her picture) cuts the inserted mask out of the result; only it goes back."""
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fd_{base}.png"}},                       # her picture (box comes from it)
         "11": {"class_type": "LoadImage", "inputs": {"image": f"ia_{base}.png"}},                      # the result with the mask on
         "2": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": "bbox/face_yolov8m.pt"}},   # face detector
         "3": {"class_type": "SAMLoader", "inputs": {"model_name": "sam_vit_b_01ec64.pth", "device_mode": "CPU"}},   # SAM on CPU: FLUX stays in VRAM
         "4": {"class_type": "BboxDetectorSEGS", "inputs": {"bbox_detector": ["2", 0], "image": ["1", 0], "threshold": 0.5,
               "dilation": 0, "crop_factor": 3.0, "drop_size": 10, "labels": "all"}},                       # the same face box
         "5": {"class_type": "SAMDetectorCombined", "inputs": {"sam_model": ["3", 0], "segs": ["4", 0], "image": ["11", 0],
               "detection_hint": "center-1", "dilation": 0, "threshold": 0.93, "bbox_expansion": 0,
               "mask_hint_threshold": 0.7, "mask_hint_use_negative": "False"}},                              # the mask object in the result
         "8": {"class_type": "MaskToImage", "inputs": {"mask": ["5", 0]}},                                 # mask -> picture
         "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": f"mo_{base}"}}}  # saved
    o = gpu_mgmt.run("comfyui_qimage", {"workflow": g, "images": {f"fd_{base}.png": b64(rgb), f"ia_{base}.png": b64(new_rgb)}},
                     1800, gpu_id="ai-02/2")                                                                 # ADetailer nodes: ai-02/2
    return Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("L")                     # white = the mask object


def graph(base, ref):
    """The official InsertAnything.json workflow in API form (same nodes, same values)."""
    return {
        "31": {"class_type": "UNETLoader", "inputs": {"unet_name": "flux1-fill-dev.safetensors", "weight_dtype": "fp8_e4m3fn"}},
        "76": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["31", 0], "lora_name": "insert-anything-lora.safetensors", "strength_model": 1.0}},
        "146": {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": "clip_l.safetensors", "clip_name2": "t5xxl_fp8_e4m3fn.safetensors", "type": "flux", "device": "default"}},
        "32": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "73": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "sigclip_vision_patch14_384.safetensors"}},
        "72": {"class_type": "StyleModelLoader", "inputs": {"style_model_name": "flux1-redux-dev.safetensors"}},
        "155": {"class_type": "LoadImage", "inputs": {"image": f"src_{base}.png"}},
        "156": {"class_type": "LoadImageMask", "inputs": {"image": f"srcm_{base}.png", "channel": "red"}},
        "78": {"class_type": "LoadImage", "inputs": {"image": f"ref_{ref}.png"}},
        "79": {"class_type": "LoadImageMask", "inputs": {"image": f"refm_{ref}.png", "channel": "red"}},
        "83": {"class_type": "ReduxProcess", "inputs": {"ref_image": ["78", 0], "ref_mask": ["79", 0]}},
        "150": {"class_type": "FillProcess", "inputs": {"source_image": ["155", 0], "ref_image": ["78", 0], "source_mask": ["156", 0], "ref_mask": ["79", 0], "iterations": 2}},
        "70": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["73", 0], "image": ["83", 0], "crop": "center"}},
        "147": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["146", 0], "text": TXT["prompt"]}},   # worn, lit like the picture
        "148": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["147", 0]}},
        "26": {"class_type": "FluxGuidance", "inputs": {"conditioning": ["147", 0], "guidance": 30}},
        "74": {"class_type": "StyleModelApply", "inputs": {"conditioning": ["26", 0], "style_model": ["72", 0], "clip_vision_output": ["70", 0], "strength": 1, "strength_type": "multiply"}},
        "38": {"class_type": "InpaintModelConditioning", "inputs": {"positive": ["74", 0], "negative": ["148", 0], "vae": ["32", 0], "pixels": ["150", 0], "mask": ["150", 1], "noise_mask": True}},
        "3": {"class_type": "KSampler", "inputs": {"model": ["76", 0], "positive": ["38", 0], "negative": ["38", 1], "latent_image": ["38", 2], "seed": random.randint(1, 2**31 - 1),
              "steps": 28, "cfg": 1, "sampler_name": "euler", "scheduler": "normal", "denoise": 1}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["32", 0]}},
        "151": {"class_type": "CropBack", "inputs": {"raw_image": ["8", 0], "old_tar_image": ["150", 2], "tar_box_yyxx_crop": ["150", 3], "crop_params": ["150", 4]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["151", 0], "filename_prefix": f"ia_{base}"}}}


DRAW = len(sys.argv) > 6 and sys.argv[6] == "draw"                     # draw him with the mask on, no pasting (owner OK 11-27)
if DRAW:                                                                  # argv[7] = his raw pictures (graph + seed inside)
    RAW, DW = Path(sys.argv[7]), TXT["draw"]                              # raw dir, words to drop / add
    MASKS_TXT = {m["level"]: m["prompt"] for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text(encoding="utf-8"))["rift_masks"]}
    for i, r in enumerate(json.loads(ERA.read_text(encoding="utf-8"))["universe"]["rift"]["list"]):
        n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
        if ONLY and n not in ONLY:
            continue
        try:
            lo = DW["lora"]; trig = lo["trigger"][str(r["level"])]           # the mask LoRA and his level's trigger word
            words = lambda t: t.replace(DW["drop"], "").replace(", no text", DW["add"].format(mask=trig + ", " + MASKS_TXT[r["level"]]) + ", no text", 1)   # mask in, "eyes visible" out
            def with_lora(gr):                                               # the mask LoRA after our 2.5D LoRA (node 4)
                gr["42"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": lo["name"], "strength_model": lo["strength"]}}
                gr["8"]["inputs"]["model"] = ["42", 0]                       # sampler uses both LoRAs
            g = json.loads(Image.open(RAW / f"{base}_normal.png").info["prompt"]); g["5"]["inputs"]["text"] = words(g["5"]["inputs"]["text"])
            g["6"]["inputs"]["text"] += DW["negative_add"]                    # not a cloth / surgical mask
            with_lora(g)                                                     # draw with the mask LoRA
            g["10"]["inputs"]["filename_prefix"] = f"draw_{base}"
            o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {}}, 1800, gpu_id="ai-02/3")   # same seed, mask words
            raw = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGB")
            s25 = json.loads(Image.open(NORMAL / f"{base}_normal.png").info["prompt"]); s25["5"]["inputs"]["text"] = words(s25["5"]["inputs"]["text"])
            s25["6"]["inputs"]["text"] += DW["negative_add"]                  # same in the 2.5D pass
            with_lora(s25)                                                   # and the mask LoRA in the 2.5D pass
            s25["20"]["inputs"]["image"], s25["10"]["inputs"]["filename_prefix"] = f"draw_{base}_raw.png", f"draw_{base}_25d"
            o = gpu_mgmt.run("comfyui_anima", {"workflow": s25, "images": {f"draw_{base}_raw.png": b64(raw)}}, 1800, gpu_id="ai-02/3")   # his own 2.5D pass
            Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).save(OUT / f"{base}_battle_suit_draw.png"); print(n, "drawn", flush=True)
        except Exception as e:  # noqa: BLE001
            print(n, "失敗", type(e).__name__, str(e)[:200], flush=True)
    sys.exit(0)
RESTYLE = len(sys.argv) > 6 and sys.argv[6] == "restyle"               # owner-approved 2.5D recipe on the head (11-28)
if RESTYLE:                                                               # Insert Anything results already in OUT
    RS = TXT["restyle"]                                                   # recipe settings (data)
    EDIT = json.loads((ROOT / "backend/data/templates/render/outfit_edit.json").read_text(encoding="utf-8"))["graph"]   # the Qwen-Edit graph
    for i, r in enumerate(json.loads(ERA.read_text(encoding="utf-8"))["universe"]["rift"]["list"]):
        n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
        if ONLY and n not in ONLY or not (OUT / f"{base}_battle_suit.png").exists():
            continue
        try:
            full = Image.open(NORMAL / f"{base}_normal.png").convert("RGBA")
            done = Image.open(OUT / f"{base}_battle_suit.png").convert("RGBA")   # mask pasted, exact shape
            diff = np.abs(np.asarray(done, np.int16) - np.asarray(full, np.int16)).max(axis=2) > 0   # where the mask is
            x0, y0, x1, y1 = Image.fromarray((diff * 255).astype(np.uint8)).getbbox()   # mask box
            cx, cy, s = (x0 + x1) // 2, (y0 + y1) // 2, int(max(x1 - x0, y1 - y0) * RS["head_scale"])   # head square around it
            box = (cx - s // 2, cy - s // 2, cx + s // 2, cy + s // 2)
            head = Image.alpha_composite(Image.new("RGBA", done.size, "white"), done).convert("RGB").crop(box).resize((RS["size"], RS["size"]), Image.LANCZOS)
            g = json.loads(json.dumps(EDIT))
            for k in g.values():
                k.pop("_note", None)
            g["21"]["inputs"]["image"], g["22"]["inputs"]["image"] = "style.png", f"rs_{base}.png"   # image 1 style, image 2 his head
            g["5"]["inputs"]["prompt"] = RS["prompt"]
            g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = RS["size"]
            g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)
            for k, src in (("31", "5"), ("32", "6")):                    # 2511 reference method (colors stay)
                g[k] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": [src, 0], "reference_latents_method": "index_timestep_zero"}}
            g["8"]["inputs"]["positive"], g["8"]["inputs"]["negative"] = ["31", 0], ["32", 0]
            g["10"]["inputs"]["filename_prefix"] = f"rs_{base}"
            o = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {"style.png": b64(Image.open(RS["style_ref"]).convert("RGB")),
                             f"rs_{base}.png": b64(head)}}, 1800, gpu_id="ai-02/0")   # plain edits card
            new = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
            pm = Image.fromarray((diff * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(4))   # only the mask area goes back
            layer = Image.new("RGBA", done.size, (0, 0, 0, 0)); layer.paste(new, box[:2])
            layer.putalpha(Image.fromarray(np.minimum(np.asarray(pm), np.asarray(full.getchannel("A")))))
            res = done.copy(); res.alpha_composite(layer)
            res.save(OUT / f"{base}_battle_suit_q.png"); print(n, "restyled", flush=True)
            subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(OUT / f"{base}_battle_suit_q.png"), "ms:~/Downloads/"], check=False)   # owner: each one at once
        except Exception as e:  # noqa: BLE001
            print(n, "失敗", type(e).__name__, str(e)[:200], flush=True)
    sys.exit(0)
MESHY = len(sys.argv) > 6 and sys.argv[6] in ("meshy", "meshy3d")      # doc/rift_mask_meshy_method.md (owner 11-28)
MESHY_KEY = sys.argv[6] if MESHY else None                             # which settings block
HARMONIZE = len(sys.argv) > 6 and sys.argv[6] in ("harmonize", "meshy", "meshy3d")  # 2.5D blend of finished results only (owner 11-27)


def harmonize(full, done_img, base, level):
    """His own 2.5D pass (graph from his normal picture), only inside the changed area, denoise 0.4, feathered edge."""
    g = json.loads(Image.open(NORMAL / f"{base}_normal.png").info["prompt"])   # Anima + our LoRA, as his picture
    dw = TXT["draw"]                                                          # words to drop / add (data)
    mt = {m["level"]: m["prompt"] for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text(encoding="utf-8"))["rift_masks"]}
    g["5"]["inputs"]["text"] = g["5"]["inputs"]["text"].replace(dw["drop"], "").replace(", no text", dw["add"].format(mask=mt[level]) + ", no text", 1)   # his words + his mask
    g["6"]["inputs"]["text"] += dw["negative_add"]                           # not a cloth mask
    g["8"]["inputs"]["denoise"], g["8"]["inputs"]["seed"] = 0.4, random.randint(1, 2**31 - 1)   # shape from Insert Anything, 2.5D look from his pass
    fe = 8                                                                    # feather (px)
    if MESHY:                                                                 # doc/rift_mask_meshy_method.md: Meshy prompts, denoise, feather
        ms = TXT[MESHY_KEY]
        g["5"]["inputs"]["text"] = ms["positive"].format(mask=mt[level])      # mask-only positive (owner-given wording)
        g["6"]["inputs"]["text"] += ms["negative_add"]                        # no bare face / human eyes
        g["8"]["inputs"]["denoise"], fe = ms["denoise"], ms["feather"]
    diff = np.abs(np.asarray(done_img, np.int16) - np.asarray(full, np.int16)).max(axis=2) > 0   # where the mask went (outside is identical)
    m = Image.fromarray((diff * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(fe))   # feathered
    g["20"]["inputs"]["image"] = f"h_{base}.png"                              # the masked result in
    g["40"] = {"class_type": "LoadImageMask", "inputs": {"image": f"hm_{base}.png", "channel": "red"}}   # blend area
    g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 0]}}   # repaint only there
    g["8"]["inputs"]["latent_image"] = ["41", 0]
    g["10"]["inputs"]["filename_prefix"] = f"h_{base}"
    rgb = Image.alpha_composite(Image.new("RGBA", done_img.size, "white"), done_img).convert("RGB")
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f"h_{base}.png": b64(rgb), f"hm_{base}.png": b64(m.convert("RGB"))}},
                     1800, gpu_id="ai-02/3")                                  # Anima card, not ai-02/2 (FLUX)
    return Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA")


if HARMONIZE:                                                             # results already in OUT: blend each, send it
    for i, r in enumerate(json.loads(ERA.read_text(encoding="utf-8"))["universe"]["rift"]["list"]):
        n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
        if ONLY and n not in ONLY or not (OUT / f"{base}_battle_suit.png").exists():
            continue
        try:
            full = Image.open(NORMAL / f"{base}_normal.png").convert("RGBA")
            h = harmonize(full, Image.open(OUT / f"{base}_battle_suit.png").convert("RGBA"), base, r["level"])
            name = f"{base}_battle_suit_{'m' if MESHY else 'h'}.png"           # meshy results kept apart
            h.save(OUT / name); print(n, "harmonized", flush=True)
            subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(OUT / name), "ms:~/Downloads/"], check=False)   # owner: each one at once
        except Exception as e:  # noqa: BLE001
            print(n, "失敗", type(e).__name__, str(e)[:200], flush=True)
    sys.exit(0)
era = json.loads(ERA.read_text(encoding="utf-8"))
todo = []                                                                # pass 1: every face area first (FLUX stays loaded in pass 2)
for i, r in enumerate(era["universe"]["rift"]["list"]):
    n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
    if ONLY and n not in ONLY:
        continue
    try:
        full = Image.open(NORMAL / f"{base}_normal.png").convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", full.size, "white"), full).convert("RGB")
        sm = face_mask(rgb, base).point(lambda v: 255 if v > 127 else 0)    # the face area to fill (detector box)
        if sm.getbbox() is None: print(n, "找不到臉，跳過", flush=True); continue   # never guess
        ov = rgb.copy(); ov.paste((255, 0, 0), mask=sm.point(lambda v: v // 2)); ov.save(OUT / f"{base}_face_mask.png")   # overlay to check
        print(n, "mask", flush=True); todo.append((n, base, r, full, rgb, sm))
    except Exception as e:  # noqa: BLE001
        print(n, "失敗", type(e).__name__, str(e)[:200], flush=True)
for n, base, r, full, rgb, sm in ([] if MASK_ONLY else todo):          # pass 2: Insert Anything
    try:
        mk = Image.open(MASKS / f"mask_level_{r['level']}.png").convert("RGBA")   # his level's mask
        ref = Image.alpha_composite(Image.new("RGBA", mk.size, "white"), mk).convert("RGB")
        refm = mk.getchannel("A").point(lambda v: 255 if v > 20 else 0)
        lv = str(r["level"])
        o = gpu_mgmt.run("comfyui_qimage", {"workflow": graph(base, lv), "images": {
            f"src_{base}.png": b64(rgb), f"srcm_{base}.png": b64(sm.convert("RGB")),
            f"ref_{lv}.png": b64(ref), f"refm_{lv}.png": b64(refm.convert("RGB"))}}, 3600, gpu_id="ai-02/2")
        new = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA")
        if new.size != full.size:
            new = new.resize(full.size, Image.LANCZOS)
        new_rgb = Image.alpha_composite(Image.new("RGBA", new.size, "white"), new).convert("RGB")   # result on white for SAM
        mo = mask_outline(rgb, new_rgb, base).point(lambda v: 255 if v > 127 else 0)   # the inserted mask's outline
        pm = Image.fromarray(np.minimum(np.asarray(mo), np.asarray(sm))).filter(ImageFilter.GaussianBlur(2))   # inside the box only, soft edge
        new.putalpha(Image.fromarray(np.minimum(np.asarray(pm), np.asarray(full.getchannel("A")))))
        res = full.copy(); res.alpha_composite(new)
        outside = np.asarray(pm) == 0
        same = (np.asarray(res)[outside] == np.asarray(full)[outside]).all()
        res.save(OUT / f"{base}_battle_suit.png"); print(n, "ok" if same else "遮罩外有差異！", flush=True)
        if SEND:                                                         # owner 11-27: each result to the Mac right away
            subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(OUT / f"{base}_battle_suit.png"), SEND], check=False)
    except Exception as e:  # noqa: BLE001
        print(n, "失敗", type(e).__name__, str(e)[:200], flush=True)
