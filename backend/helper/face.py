"""Head-shot maid (owner 12-02): YOLO face crop and Gemma questions, through gpu_mgmt only. Used by controller.headshot
(the photo check before a maid is made) and worker.render (the face + hair step)."""
import base64                                                        # pictures travel as base64
import io                                                            # picture bytes
import json                                                          # Gemma answers JSON

import numpy as np                                                   # the face mask
from PIL import Image                                                # crop

from provider import gpu_mgmt                                        # the only way to the GPUs

WAIT_S = 1800                                                        # as the worker


def b64(pic: bytes) -> str:                                          # bytes -> base64 text for gpu_mgmt
    return base64.b64encode(pic).decode()


def crop(photo: bytes, wf: dict, tag: str) -> bytes:                 # YOLO box -> square crop (wf = workflow face_detect)
    c = wf["config"]                                                 # model, threshold, crop_scale, crop_px
    im = Image.open(io.BytesIO(photo)).convert("RGB")                # the photo (png / jpg / webp)
    b = io.BytesIO(); im.save(b, "PNG")                              # sent as png
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"{tag}.png"}},
         "2": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": c["model"]}},
         "4": {"class_type": "BboxDetectorSEGS", "inputs": {"bbox_detector": ["2", 0], "image": ["1", 0], "threshold": c["threshold"],
               "dilation": 0, "crop_factor": 1.0, "drop_size": 10, "labels": "all"}},
         "6": {"class_type": "SegsToCombinedMask", "inputs": {"segs": ["4", 0]}},
         "8": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 0]}},
         "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": tag}}}   # the face box as a mask
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": {f"{tag}.png": b64(b.getvalue())}}, WAIT_S, gpu_id=wf["gpu_id"])
    m = np.asarray(Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("L")) > 127   # face pixels
    ys, xs = np.nonzero(m)
    if not len(xs):                                                  # no face at all
        return b""
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2   # face centre
    s = int(max(np.ptp(xs), np.ptp(ys)) * c["crop_scale"])          # square side
    x0, y0 = int(cx - s / 2), int(cy - s / 2)                        # top left
    out = io.BytesIO()
    im.crop((x0, y0, x0 + s, y0 + s)).resize((c["crop_px"],) * 2, Image.LANCZOS).save(out, "PNG")   # square, crop_px
    return out.getvalue()


def ask(q: str, pic: bytes) -> str:                                  # one Gemma answer about one picture
    b = io.BytesIO(); Image.open(io.BytesIO(pic)).convert("RGB").save(b, "PNG")   # Ollama cannot read webp: always PNG (12-02)
    return gpu_mgmt.chat("gemma3_12b_chat", [{"role": "user", "content": q, "images": [b64(b.getvalue())]}], WAIT_S).strip().strip("`")


def ok(answer: str) -> bool:                                         # the check answer: one clear adult woman
    try:
        a = json.loads(answer.removeprefix("json").strip())          # Gemma may prefix "json"
    except ValueError:                                               # not JSON: refused
        return False
    return a.get("faces") == 1 and bool(a.get("clear")) and a.get("gender") == "female" and bool(a.get("adult"))
