"""Meshy fix step 1 (owner 11-28, pasted): YOLO-Face finds the head on the full-body picture, the head is cut out and resized to
512x512 for MediaPipe. YOLO face_yolov8m via gpu_mgmt (ai-02/2). Writes <stem>_head512.png and <stem>_head512.json (where it came from).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_face_crop.py <out dir> <picture.png>..."""
import base64, io, json, sys                                             # transport, box file, args
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                            # noqa: E402  the only way to the GPUs

OUT, PICS = Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]
OUT.mkdir(parents=True, exist_ok=True)


def b64(im):
    buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()


for pic in PICS:
    full = Image.open(pic).convert("RGBA")
    rgb = Image.alpha_composite(Image.new("RGBA", full.size, "white"), full).convert("RGB")
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fd_{pic.stem}.png"}},
         "2": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": "bbox/face_yolov8m.pt"}},   # YOLO-Face
         "4": {"class_type": "BboxDetectorSEGS", "inputs": {"bbox_detector": ["2", 0], "image": ["1", 0], "threshold": 0.5,
               "dilation": 0, "crop_factor": 3.0, "drop_size": 10, "labels": "all"}},
         "6": {"class_type": "SegsToCombinedMask", "inputs": {"segs": ["4", 0]}},
         "8": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 0]}},
         "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": f"fd_{pic.stem}"}}}
    try:
        o = gpu_mgmt.run("comfyui_qimage", {"workflow": g, "images": {f"fd_{pic.stem}.png": b64(rgb)}}, 1800, gpu_id="ai-02/2")
        box = np.asarray(Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("L")) > 127
        ys, xs = np.nonzero(box)
        cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2       # face centre
        s = int(max(np.ptp(xs), np.ptp(ys)) * 1.6)                                 # head = face box with room for hair
        x0, y0 = int(cx - s / 2), int(cy - s / 2)
        head = full.crop((x0, y0, x0 + s, y0 + s)).resize((512, 512), Image.LANCZOS)   # head, 512x512
        head.save(OUT / f"{pic.stem}_head512.png")
        (OUT / f"{pic.stem}_head512.json").write_text(json.dumps({"x0": x0, "y0": y0, "size": s}))
        print(pic.name, "頭部已裁出", x0, y0, s, flush=True)
    except Exception as e:  # noqa: BLE001
        print(pic.name, "失敗", type(e).__name__, str(e)[:200], flush=True)
