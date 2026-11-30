"""Event page backgrounds: sites/<site>/<event>/final/*.png of one era -> <dst_era>/media/events/<site>/<event>/pN.png
(RealESRGAN x4 + lanczos to --size via gpu_mgmt) and pN.json (provenance). Existing outputs are skipped, never overwritten."""
import argparse, base64, hashlib, json, sys                                  # CLI, image upload, sha256, record, exit
from pathlib import Path                                                     # paths
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))     # repo backend/ (for provider)
from provider import gpu_mgmt                                                # the only way to a GPU
ap = argparse.ArgumentParser()                                               # arguments: no data in code
ap.add_argument("src_era"); ap.add_argument("dst_era")                       # mac_sync era folder; repo era folder
ap.add_argument("--size", required=True)                                     # e.g. 1440x3120 (owner's pick)
ap.add_argument("--model", required=True)                                    # e.g. RealESRGAN_x4plus.pth
ap.add_argument("--gpu", required=True)                                      # e.g. ai-02/3
a = ap.parse_args(); W, H = map(int, a.size.split("x"))                      # target width, height
for fin in sorted(Path(a.src_era).glob("sites/*/*/final")):                  # one final/ folder per event
    site, event = fin.parent.parent.name, fin.parent.name                    # identified by folders only
    pages = {}                                                               # page no -> final file
    for f in sorted(fin.glob("*.png")):                                      # the event's finals
        no = int(f.name[:2])                                                 # leading 2 digits = page no
        if no in pages: sys.exit(f"stop: {site}/{event} p{no}: {pages[no].name} + {f.name}")   # 2 finals: owner decides
        pages[no] = f                                                        # keep it
    out = Path(a.dst_era) / "media" / "events" / site / event                # media/events/<site>/<event>/
    out.mkdir(parents=True, exist_ok=True)                                   # create the event folder
    for no, f in sorted(pages.items()):                                      # p1, p2, p3
        png = out / f"p{no}.png"                                             # the page image
        if png.exists(): print("skip", png); continue                        # never overwrite
        raw = f.read_bytes()                                                 # the final as on the Mac
        g = {"1": {"class_type": "LoadImage", "inputs": {"image": "in.png"}},                       # the final
             "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": a.model}},          # upscaler
             "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},  # x4
             "4": {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos",
                                                         "width": W, "height": H, "crop": "center"}},  # down to size
             "5": {"class_type": "SaveImage", "inputs": {"images": ["4", 0], "filename_prefix": "event_bg"}}}  # result
        r = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {"in.png": base64.b64encode(raw).decode()}},
                         900, gpu_id=a.gpu)                                  # one job, waits up to 15 min
        png.write_bytes(gpu_mgmt.fetch(r["files"][0]["url"]))                # save pN.png
        (out / f"p{no}.json").write_text(json.dumps({"source": str(f), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "size": a.size, "model": a.model, "gpu": a.gpu, "job_id": r["job_id"]}, indent=1))   # provenance
        print("ok", png, flush=True)                                         # progress line
