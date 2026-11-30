"""Upscale media-pool pictures for the largest phones (owner 11-29: 1440x3120 and up). For each asset id: its file
through the API -> wf.scene_upscale's x4 model (default the setting's upscalers[0] of a ui_frames spec, or --model)
through gpu_mgmt -> resized to --scale x the original (LANCZOS) -> a JPEG (backgrounds) uploaded to the pool and
approved; the old picture stays. Prints old id -> new id. Exception types only.

  python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/upscale_asset.py --scale 2 <asset id> ...
"""
import argparse
import base64
import io
import os
import sys
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "script"))
from provider import gpu_mgmt                                        # noqa: E402
from ui_frames import upscale_graph                                  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("ids", nargs="+")
ap.add_argument("--scale", type=float, default=2.0)
ap.add_argument("--model", default="4x_foolhardy_Remacri.pth")
a = ap.parse_args()
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}; U = "http://127.0.0.1:4800/api/v1/admin"
for aid in a.ids:
    src = Image.open(io.BytesIO(httpx.get(f"{U}/assets/{aid}/file", headers=H, timeout=120, follow_redirects=True).content)).convert("RGB")
    b = io.BytesIO(); src.save(b, "PNG")
    kind, gid, g = upscale_graph("bg.png", a.model)
    try:
        o = gpu_mgmt.run(kind, {"workflow": g, "images": {"bg.png": base64.b64encode(b.getvalue()).decode()}}, 900, gpu_id=gid)
    except gpu_mgmt.GpuUnavailable as e:
        print(aid, "failed:", type(e).__name__, e.reason); continue
    big = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGB")
    big = big.resize((round(src.width * a.scale), round(src.height * a.scale)), Image.LANCZOS)
    out = io.BytesIO(); big.save(out, "JPEG", quality=90, optimize=True)
    r = httpx.post(f"{U}/assets/upload", headers=H, json={"kind": "media", "filename": f"{aid}_x{a.scale:g}.jpg",
                   "data_b64": base64.b64encode(out.getvalue()).decode()}, timeout=300); r.raise_for_status()
    nid = r.json()["id"]
    httpx.post(f"{U}/assets/{nid}/approve", headers=H, json={"note": f"owner 11-29: {a.scale:g}x for the largest phones (from {aid})"})
    print(aid, "->", nid, big.size, len(out.getvalue()) // 1024, "KB")
