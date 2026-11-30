"""ONE Meshy image-to-image call that draws every UI piece of a screen on one transparent sheet (owner 11-29: "send us
everything at once, i don't want to overpay"). Reads backend/data/global/ui_frames/<screen>.json "meshy_sheet" and the
design (source_asset_id) through the API; prints the task id and waits; the result reaches the media pool through the
meshy sync (POST /admin/media/sync/meshy). Costs credits once per run. Prints exception types only.

  python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/ui_meshy_sheet.py sortie
  ... ui_meshy_sheet.py sortie --slice <out dir> [--only a,b]   # cut the sheet (meshy_slices), 4x each (gpu_mgmt), keep alpha
  ... ui_meshy_sheet.py sortie --lighten <out dir>   # meshy_lighten: gold ornaments in given boxes toward the paper
  ... ui_meshy_sheet.py home --opaque <dir>          # "opaque": half-transparent parts back to solid (alpha x factor)
  ... ui_meshy_sheet.py home --swap-icon <dir> <icon dir>   # "swap_icon": a bar with another icon (e.g. gem for coin)
"""
import base64
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import meshy                                           # noqa: E402

spec = json.loads((ROOT / "backend/data/global/ui_frames" / f"{sys.argv[1]}.json").read_text(encoding="utf-8"))
m = spec["meshy_sheet"]
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}
if "--opaque" in sys.argv:                                           # half-transparent parts back to solid (no AI)
    import numpy as np
    from PIL import Image
    out = Path(sys.argv[sys.argv.index("--opaque") + 1])
    for code, f in spec["opaque"].items():
        if code == "note":
            continue
        a = np.asarray(Image.open(out / f"{code}.png").convert("RGBA")).copy()
        if isinstance(f, dict):                                      # every pixel with some colour: fully solid
            a[..., 3] = np.where(a[..., 3] > f["solid_above"], 255, 0).astype("uint8")
            a = np.asarray(Image.fromarray(a).filter(__import__("PIL.ImageFilter", fromlist=["x"]).SMOOTH)).copy() if False else a
        else:
            a[..., 3] = np.clip(a[..., 3].astype(float) * f, 0, 255).astype("uint8")
        Image.fromarray(a).save(out / f"{code}_solid.png"); print(code, "solid ->", f"{code}_solid.png")
    sys.exit(0)
if "--swap-icon" in sys.argv:                                        # a bar with another icon in place of its own
    from PIL import Image
    i = sys.argv.index("--swap-icon"); out, icons = Path(sys.argv[i + 1]), Path(sys.argv[i + 2])
    for code, k in spec["swap_icon"].items():
        if code == "note":
            continue
        base = Image.open(out / f"{k['base']}.png").convert("RGBA"); W_, H_ = base.size
        pct = lambda bx, w, h: (int(bx[0] * w / 100), int(bx[1] * h / 100), int(bx[2] * w / 100), int(bx[3] * h / 100))
        src = Image.open(icons / f"{k['icon_from']}.png").convert("RGBA")
        icon = src.crop(pct(k["icon_box"], *src.size)); icon = icon.crop(icon.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
        cx0, cy0, cx1, cy1 = pct(k["cover_box"], W_, H_)
        bar = base.copy()
        bar.paste((0, 0, 0, 0), (cx0, cy0, cx1 - int(0.12 * (cx1 - cx0)), cy1))   # the old icon out (the bar's left end stays)
        s_ = (cy1 - cy0) * 0.82 / icon.height; icon = icon.resize((int(icon.width * s_), int(icon.height * s_)), Image.LANCZOS)
        bar.alpha_composite(icon, (cx0 + ((cx1 - cx0) - icon.width) // 2 - int(0.05 * (cx1 - cx0)), cy0 + ((cy1 - cy0) - icon.height) // 2))
        bar.save(out / f"{code}.png"); print(code, "->", f"{code}.png", bar.size)
    sys.exit(0)
if "--lighten" in sys.argv:                                          # make given ornaments lighter (no AI, no credits)
    import numpy as np
    from PIL import Image
    out = Path(sys.argv[sys.argv.index("--lighten") + 1])
    for code, k in spec["meshy_lighten"].items():
        if code == "note":
            continue
        im = Image.open(out / f"{code}.png").convert("RGBA"); a = np.asarray(im).astype(float)
        H_, W_ = a.shape[:2]
        for x0, y0, x1, y1 in k["boxes"]:
            r = a[int(y0 * H_ / 100):int(y1 * H_ / 100), int(x0 * W_ / 100):int(x1 * W_ / 100)]
            paper = np.median(r[..., :3].reshape(-1, 3), axis=0)     # the paper around them
            gold = (r[..., 0] - r[..., 2] > 60)                      # gold / brown pixels (paper is pale)
            r[gold, :3] = r[gold, :3] * (1 - k["amount"]) + paper * k["amount"]
        Image.fromarray(a.astype("uint8")).save(out / f"{code}_light.png"); print(code, "lighter ->", f"{code}_light.png")
    sys.exit(0)
if "--slice" in sys.argv:                                            # cut the sheet that came back, no new Meshy call
    import io
    from PIL import Image
    sys.path.insert(0, str(ROOT / "script"))
    from ui_frames import upscale_graph                              # wf.scene_upscale's x4 with a chosen model
    from provider import gpu_mgmt
    out = Path(sys.argv[sys.argv.index("--slice") + 1]); out.mkdir(parents=True, exist_ok=True)
    pool = httpx.get("http://127.0.0.1:4800/api/v1/admin/media", params={"folder": "meshy", "limit": 1000}, headers=H, timeout=60)
    sheet_id = next(x["id"] for x in pool.json() if (x.get("source") or {}).get("task_id") == m["task_id"])
    sheet = Image.open(io.BytesIO(httpx.get(f"http://127.0.0.1:4800/api/v1/admin/assets/{sheet_id}/file", headers=H, timeout=60, follow_redirects=True).content)).convert("RGBA")
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None   # e.g. --only close
    for code, box in spec["meshy_slices"].items():
        if code == "note" or (only and code not in only):
            continue
        piece = sheet.crop(tuple(box)); piece = piece.crop(piece.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())   # trim to the piece
        b = io.BytesIO(); piece.convert("RGB").save(b, "PNG")
        kind, gid, ug = upscale_graph("piece.png", (spec.get("upscalers") or [None])[0])
        try:
            o = gpu_mgmt.run(kind, {"workflow": ug, "images": {"piece.png": base64.b64encode(b.getvalue()).decode()}}, 900, gpu_id=gid)
        except gpu_mgmt.GpuUnavailable as e:
            print(code, "failed:", type(e).__name__, e.reason, flush=True); continue
        big = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA")
        if m.get("remove_background", True):
            big.putalpha(piece.getchannel("A").resize(big.size, Image.LANCZOS))   # the sheet's transparency, 4x
        else:                                                        # solid background: cut out with RMBG (gpu_mgmt)
            from ui_frames import cutout_graph
            bb = io.BytesIO(); big.convert("RGB").save(bb, "PNG")
            kind2, cg = cutout_graph("piece.png")
            try:
                o2 = gpu_mgmt.run(kind2, {"workflow": cg, "images": {"piece.png": base64.b64encode(bb.getvalue()).decode()}}, 900)
            except gpu_mgmt.GpuUnavailable as e:
                print(code, "cut-out failed:", type(e).__name__, e.reason, flush=True); continue
            big = Image.open(io.BytesIO(gpu_mgmt.fetch(o2["files"][0]["url"]))).convert("RGBA")
        big.save(out / f"{code}.png"); print(code, "ok", piece.size, "->", big.size, flush=True)
    sys.exit(0)
raw = httpx.get(f"http://127.0.0.1:4800/api/v1/admin/assets/{spec['source_asset_id']}/file", headers=H, timeout=60, follow_redirects=True).content
ref = "data:image/png;base64," + base64.b64encode(raw).decode()
try:
    tid = meshy.create_image_to_image(m["ai_model"], m["prompt"], [ref], m["aspect_ratio"], m["remove_background"])
    print("task", tid, flush=True)
    while True:
        t = meshy.image_task(tid)
        print("status", t.get("status"), t.get("progress"), flush=True)
        if t.get("status") in ("SUCCEEDED", "FAILED", "CANCELED", "EXPIRED"):
            print("done", t.get("status"), "credits", t.get("consumed_credits"), "images", len(t.get("image_urls") or []), flush=True)
            break
        time.sleep(15)
except meshy.MeshyError as e:
    print("failed:", type(e).__name__, e)
