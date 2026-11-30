"""Extract UI frames from a design picture with ComfyUI (owner 11-29: "could you actually have comfyui extract the
frame?"). Reads backend/data/global/ui_frames/<screen>.json: the design (a media-pool asset), each frame's box (% of
the design) and the edit instruction. For each frame: crop -> Qwen-Image-Edit-2511 (gpu_mgmt kind comfyui_edit,
card ai-02/0, workflow wf.outfit_edit_qwen read through the API, one image) clears the inside -> optional RMBG
cut-out -> RealESRGAN x4 (wf.scene_upscale) -> saved to --out for review. Run with script/env_run.py (ADMIN_KEY, GPU_MGMT_*); prints exception types only.

  python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/ui_frames.py sortie --only card --out <dir>
"""
import argparse
import base64
import copy
import io
import json
import os
import random
import sys
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402  - jobs + result files (gpu_mgmt only)

API = "http://127.0.0.1:4800/api/v1/admin"


def api(path: str) -> httpx.Response:
    r = httpx.get(API + path, headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=60, follow_redirects=True)
    r.raise_for_status()
    return r


def edit_graph(src: str, prompt: str, w: int, h: int) -> dict:
    """wf.outfit_edit_qwen's graph with one image (as worker/render.py outfit_graph without a reference)."""
    g = copy.deepcopy(api("/settings/wf.outfit_edit_qwen").json()["value"]["graph"]["graph"])
    for n in g.values():
        n.pop("_note", None)
    g["21"]["inputs"]["image"] = src
    g["5"]["inputs"]["prompt"] = prompt
    del g["22"]
    for n in ("5", "6"):
        g[n]["inputs"].pop("image2", None)
    g["7"]["inputs"].update(width=w, height=h)                       # the crop's size (multiple of 16)
    g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)
    g["10"]["inputs"]["filename_prefix"] = "ui_frame"
    return g


def keep_border(crop: Image.Image, edit: Image.Image, k: dict, scale: float, origin: tuple[float, float]) -> Image.Image:
    """Paste the frame itself back from the design over the edit (owner 11-29: the AI never keeps it): only red and gold
    pixels near the border (ring / corner, design px) are taken, feathered, so no square seams; the design's top-right
    corner (under the close button) is the top-left one mirrored. Outside the red border becomes transparent, except the
    gold ornaments that stick out."""
    import numpy as np
    from PIL import ImageFilter
    W, H = crop.size
    px = lambda v: max(1, round(v * scale))
    bx0, by0, bx1, by1 = (px(v - o) for v, o in zip(k["border"], (origin[0], origin[1], origin[0], origin[1])))   # red border in crop px
    a = np.asarray(crop.convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r > 110) & (g < 90) & (b < 90)
    gold = (r > 140) & (g > 90) & (b < 120) & (r - b > 70)
    frame = red | gold                                               # the frame's own colors (paper is light and grey-beige)
    yy, xx = np.mgrid[0:H, 0:W]
    band, ring = px(k["band"]), px(k["out"])
    cor = min(px(k["corner_top"]), W // 2); cb = px(k["corner_bottom"])
    inside = (xx >= bx0) & (xx <= bx1) & (yy >= by0) & (yy <= by1)
    whole = inside & ((xx - bx0 < band) | (bx1 - xx < band) | (yy - by0 < band) | (by1 - yy < band))   # the band, as drawn
    outside_near = ~inside & (np.minimum.reduce([abs(xx - bx0), abs(xx - bx1), abs(yy - by0), abs(yy - by1)]) <= ring)
    corners = ((np.minimum(abs(xx - bx0), abs(xx - bx1)) <= np.where(yy < (by0 + by1) / 2, cor, cb))
               & (np.where(yy < (by0 + by1) / 2, abs(yy - by0) <= cor, abs(yy - by1) <= cb)))
    m = whole | (frame & (outside_near | corners))
    ring = band
    if k.get("tr") == "mirror_tl":                                   # top-right corner: the top-left one, mirrored
        c = min(cor + ring, W // 2)                                   # the top-left corner block
        tl, tlm = crop.crop((0, 0, c, c + ring)), m[:c + ring, :c]
        src = np.asarray(crop.convert("RGB")).copy()
        src[:c + ring, W - c:] = np.asarray(tl.transpose(Image.FLIP_LEFT_RIGHT))
        m[:c + ring, W - c:] = tlm[:, ::-1]
        crop = Image.fromarray(src.astype("uint8"))
        m[:c + ring, W - 2 * c:W - c] &= whole[:c + ring, W - 2 * c:W - c]   # nothing of the close button next to it
    if k.get("clean_side"):                                          # between the corners: a clean stretch of the band, tiled
        src = np.asarray(crop.convert("RGB")).copy()
        oy, ox = origin[1], origin[0]
        s0, s1 = (px(v - oy) for v in k["clean_side"]); t0, t1 = (px(v - ox) for v in k["clean_top"])
        o_ = ring + 2                                                # the band + what sticks out
        fe = px(12)                                                  # feather where the stretched band meets a corner
        def put(region, piece, axis):                               # blend the stretched piece in at both ends
            n = region.shape[axis]
            w = np.ones(n); r_ = np.linspace(0, 1, min(fe, n // 4) + 2)[1:-1]
            w[:len(r_)] = r_; w[n - len(r_):] = r_[::-1]
            w = w.reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
            return (piece * w + region * (1 - w)).astype(region.dtype)
        for xa, xb in ((bx0 - o_, bx0 + band + 3), (bx1 - band - 2, bx1 + o_ + 1)):   # left, right: one clean stretch (+3 px over the mask's edge)
            xa, xb = max(0, xa), min(W, xb); ya, yb = by0 + cor - fe, by1 - cb + fe
            seg = Image.fromarray(src[s0:s1, xa:xb]).resize((xb - xa, yb - ya), Image.LANCZOS)
            src[ya:yb, xa:xb] = put(src[ya:yb, xa:xb].astype(float), np.asarray(seg).astype(float), 0)
        for ya, yb in ((by0 - o_, by0 + band + 3), (by1 - band - 2, by1 + o_ + 1)):   # top, bottom
            ya, yb = max(0, ya), min(H, yb); xa, xb = bx0 + cor - fe, bx1 - cor + fe
            seg = Image.fromarray(src[ya:yb, t0:t1]).resize((xb - xa, yb - ya), Image.LANCZOS)
            src[ya:yb, xa:xb] = put(src[ya:yb, xa:xb].astype(float), np.asarray(seg).astype(float), 1)
        crop = Image.fromarray(src.astype("uint8"))
        a2 = src.astype(int); r, g, b = a2[..., 0], a2[..., 1], a2[..., 2]   # colors again, on the tiled bands
        frame = ((r > 110) & (g < 90) & (b < 90)) | ((r > 140) & (g > 90) & (b < 120) & (r - b > 70))
        m = whole | (frame & (outside_near | corners))
        if k.get("tr") == "mirror_tl":
            m[:c + ring, W - c:] = tlm[:, ::-1]
    mask = Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = Image.composite(crop.convert("RGB"), edit.convert("RGB"), mask).convert("RGBA")
    inside = Image.new("L", (W, H), 0)
    inside.paste(255, (bx0, by0, bx1 + 1, by1 + 1))                 # inside the red border: kept
    alpha = Image.fromarray(np.maximum(np.asarray(inside), np.asarray(mask)).astype("uint8"))   # + ornaments outside
    out.putalpha(alpha)
    return out


def upscale_graph(src: str, model: str | None = None) -> tuple[str, str | None, dict]:
    """wf.scene_upscale's x4 (nodes 1-3) without its resize; model = another installed x4 model (owner 11-29)."""
    wf = api("/settings/wf.scene_upscale").json()["value"]
    gr = wf["graph"]; gr = gr.get("graph", gr)                         # files keep {"graph": {...}} or the nodes
    g = {k: v for k, v in copy.deepcopy(gr).items() if k in ("1", "2", "3")}
    g["1"]["inputs"]["image"] = src
    if model:
        g["2"]["inputs"]["model_name"] = model
    g["5"] = {"class_type": "SaveImage", "inputs": {"images": ["3", 0], "filename_prefix": "ui_frame_x4"}}
    return wf["gpu_kind"], wf.get("gpu_id"), g


def cutout_graph(src: str) -> tuple[str, dict]:
    """LoadImage -> the RMBG node of wf.style_25d_anima -> SaveImage (transparent outside the frame)."""
    st = api("/settings/wf.style_25d_anima").json()["value"]
    rm = st["graph"]["rmbg"]                                         # the cut-out node lives in its graph block
    return st["graph"].get("kind") or st["gpu_kind"], {"1": {"class_type": "LoadImage", "inputs": {"image": src}},
                            "2": {"class_type": rm["class_type"], "inputs": {**rm["inputs"], "image": ["1", 0]}},
                            "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": "ui_frame_cut"}}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("screen")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec = json.loads((ROOT / "backend/data/global/ui_frames" / f"{a.screen}.json").read_text(encoding="utf-8"))
    design = Image.open(io.BytesIO(api(f"/assets/{spec['source_asset_id']}/file").content)).convert("RGB")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for f in spec["frames"]:
        if a.only and f["code"] not in a.only:
            continue
        x, y, w, h = (v / 100 for v in f["box"])
        crop = design.crop((round(x * design.width), round(y * design.height), round((x + w) * design.width), round((y + h) * design.height)))
        small = max(crop.size) < 256                                 # tiny pieces: 4x first, then clear (owner: high res)
        if small:
            kind, gid, ug = upscale_graph("small.png", (spec.get("upscalers") or [None])[0])
            bs = io.BytesIO(); crop.save(bs, "PNG")
            os_ = gpu_mgmt.run(kind, {"workflow": ug, "images": {"small.png": base64.b64encode(bs.getvalue()).decode()}}, 900, gpu_id=gid)
            crop = Image.open(io.BytesIO(gpu_mgmt.fetch(os_["files"][0]["url"]))).convert("RGB")
        W, H = (crop.width // 16) * 16, (crop.height // 16) * 16
        crop = crop.resize((W, H), Image.LANCZOS)
        crop.save(out / f"{f['code']}_crop.png")
        b = io.BytesIO(); crop.save(b, "PNG")
        name = f"ui_{a.screen}_{f['code']}.png"
        try:
          if f.get("paper"):                                         # a new paper inside (owner 11-29: change the pattern)
            pw = api(f"/settings/{f['paper']['workflow']}").json()["value"]
            pg = copy.deepcopy(pw["graph"]["graph"])
            pg["5"]["inputs"]["text"] = f["paper"]["prompt"]
            pg["7"]["inputs"].update(width=W, height=H)
            pg["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)
            o = gpu_mgmt.run(pw["gpu_kind"], {"workflow": pg}, 900, gpu_id=pw.get("gpu_id"))
            pic = gpu_mgmt.fetch(o["files"][0]["url"])
          elif f.get("edit") is False:                               # nothing to clear: the piece as drawn
            pic, o = b.getvalue(), {}
          else:
            o = gpu_mgmt.run("comfyui_edit", {"workflow": edit_graph(name, f.get("prompt") or spec["edit_prompt"], W, H),
                                              "images": {name: base64.b64encode(b.getvalue()).decode()}}, 900, gpu_id="ai-02/0")
            pic = gpu_mgmt.fetch(o["files"][0]["url"])
          if True:                                                   # the steps after the clear
            (out / f"{f['code']}_edit.png").write_bytes(pic)
            if f.get("keep_border"):                                 # the frame from the design, the inside from the edit
                ed = Image.open(io.BytesIO(pic)).convert("RGB").resize(crop.size, Image.LANCZOS)   # same size as the crop
                fixed = keep_border(crop, ed, f["keep_border"], W / (w * design.width), (x * design.width, y * design.height))
                b2 = io.BytesIO(); fixed.save(b2, "PNG"); pic = b2.getvalue()
                (out / f"{f['code']}_fixed.png").write_bytes(pic)
            src_pic = pic
            o3 = {}
            for i, model in enumerate([] if small or f.get("no_upscale") else (spec.get("upscalers") or [None])):   # 4x each (small ones already are; no_upscale: source is big enough)
                kind, gid, ug = upscale_graph("edit.png", model)
                o3 = gpu_mgmt.run(kind, {"workflow": ug, "images": {"edit.png": base64.b64encode(src_pic).decode()}}, 900, gpu_id=gid)
                pic = gpu_mgmt.fetch(o3["files"][0]["url"])
                srcim = Image.open(io.BytesIO(src_pic))
                if srcim.mode == "RGBA":                             # the upscaler drops alpha: put it back, resized
                    big = Image.open(io.BytesIO(pic)).convert("RGB").convert("RGBA")
                    big.putalpha(srcim.getchannel("A").resize(big.size, Image.LANCZOS))
                    bb = io.BytesIO(); big.save(bb, "PNG"); pic = bb.getvalue()
                (out / f"{f['code']}_x4_{(model or 'default').split('.')[0]}.png").write_bytes(pic)
            if f.get("cutout"):
                kind, cg = cutout_graph("edit.png")
                o2 = gpu_mgmt.run(kind, {"workflow": cg, "images": {"edit.png": base64.b64encode(pic).decode()}}, 900)
                pic = gpu_mgmt.fetch(o2["files"][0]["url"])
        except gpu_mgmt.GpuUnavailable as e:
            print(f["code"], "failed:", type(e).__name__, e.reason)
            continue
        if f.get("clear"):                                           # small areas to clear (% of the piece), e.g. bits of other things
            im = Image.open(io.BytesIO(pic)).convert("RGBA")
            for x0, y0, x1, y1 in f["clear"]:
                im.paste((0, 0, 0, 0), (int(x0 * im.width / 100), int(y0 * im.height / 100), int(x1 * im.width / 100), int(y1 * im.height / 100)))
            bc = io.BytesIO(); im.save(bc, "PNG"); pic = bc.getvalue()
        (out / f"{f['code']}.png").write_bytes(pic)
        print(f["code"], "ok", Image.open(io.BytesIO(pic)).size, "gpu jobs", o.get("job_id"), o3.get("job_id"))


if __name__ == "__main__":
    main()
