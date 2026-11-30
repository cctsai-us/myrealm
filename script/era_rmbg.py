"""Owner 11-27 "always transparent": cut out the background of pictures already made (no new drawing). Each <dir>/*.png
goes through the approved RMBG node (templates/render/style_25d.json "rmbg") via gpu_mgmt; the result is written to
<dir>_alpha/ with the same name (the original stays). Anima / image cards only, rotated.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/era_rmbg.py <dir>"""
import base64
import concurrent.futures as cf
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402

SRC = Path(sys.argv[1]); OUT = SRC.parent / (SRC.name + "_alpha"); OUT.mkdir(exist_ok=True)
RMBG = json.loads((ROOT / "backend" / "data" / "templates" / "render" / "style_25d.json").read_text(encoding="utf-8"))["rmbg"]
CARDS = ("ai-02/2", "ai-02/3", "ai-01/3")


def one(i_f):
    i, f = i_f
    if (OUT / f.name).exists():
        return f.name, "exists"
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f.name}},
         "2": {"class_type": RMBG["class_type"], "inputs": {**RMBG["inputs"], "image": ["1", 0]}},
         "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": "alpha_" + f.stem}}}
    try:
        out = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f.name: base64.b64encode(f.read_bytes()).decode()}},
                           3600, gpu_id=CARDS[i % len(CARDS)])
        (OUT / f.name).write_bytes(gpu_mgmt.fetch((out.get("files") or [{}])[0]["url"]))
        return f.name, "ok"
    except Exception as e:
        return f.name, f"失敗 {type(e).__name__}"


with cf.ThreadPoolExecutor(max_workers=3) as ex:
    for name, st in ex.map(one, enumerate(sorted(SRC.glob("*.png")))):
        print(name, st, flush=True)
