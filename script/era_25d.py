"""Owner rules: every finished picture is 2.5D and transparent. Runs the approved 2.5D pass on pictures already made by
era_gen_media.py: templates/render/style_25d.json (Anima + mymaid25d LoRA img2img, its denoise, its RMBG cut-out), the
same graph and steps as worker/render.py style_graph. Prompt = the picture's own prompt from <dir>/prompts.json;
negative = setting new_maid_negative + style_25d negative_extra. Output: <dir>_25d/<same name> (originals stay).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/era_25d.py <dir> [base_url]"""
import base64
import concurrent.futures as cf
import copy
import json
import os
import random
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402

SRC = Path(sys.argv[1])
DEN = float(sys.argv[3]) if len(sys.argv) > 3 else None                  # optional denoise to try (owner 11-28); default = style_25d.json
OUT = SRC.parent / (SRC.name + "_25d" + (f"_d{DEN}" if DEN is not None else "")); OUT.mkdir(exist_ok=True)
BASE = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:4800").rstrip("/") + "/api/v1/admin"
TPL = ROOT / "backend" / "data" / "templates" / "render"
ST = json.loads((TPL / "style_25d.json").read_text(encoding="utf-8"))   # denoise, negative_extra, rmbg
GRAPH = json.loads((TPL / "new_maid.json").read_text(encoding="utf-8"))["graph"]
CARDS = ("ai-02/2", "ai-02/3", "ai-01/3")                            # Anima cards
r = httpx.get(f"{BASE}/settings/new_maid_negative", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
NEG = f"{r.json()['value']}, {ST['negative_extra']}"
PROMPTS = {x["file"]: x["prompt"] for x in json.loads((SRC / "prompts.json").read_text(encoding="utf-8"))}


def graph(prompt: str, name: str, seed: int) -> dict:                 # as worker/render.py style_graph
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)
    g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = prompt, NEG
    del g["7"]                                                       # no empty latent: start from the picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": name}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"].update(latent_image=["21", 0], denoise=ST["denoise"] if DEN is None else DEN, seed=seed)
    g["30"] = {"class_type": ST["rmbg"]["class_type"], "inputs": {**ST["rmbg"]["inputs"], "image": ["9", 0]}}
    g["10"]["inputs"].update(images=["30", 0], filename_prefix="25d_" + name[:-4])
    return g


def one(i_f):
    i, f = i_f
    if (OUT / f.name).exists():
        return f.name, "exists"
    try:
        out = gpu_mgmt.run("comfyui_anima", {"workflow": graph(PROMPTS[f.name], f.name, random.randint(1, 2**31 - 1)),
                                             "images": {f.name: base64.b64encode(f.read_bytes()).decode()}},
                           3600, gpu_id=CARDS[i % len(CARDS)])
        print("job", out.get("job_id"), f.name, flush=True)          # ids kept, so queued jobs can be cancelled
        (OUT / f.name).write_bytes(gpu_mgmt.fetch((out.get("files") or [{}])[0]["url"]))
        return f.name, "ok"
    except Exception as e:
        return f.name, f"失敗 {type(e).__name__}"


with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for name, st in ex.map(one, enumerate(sorted(f for f in SRC.glob("*.png") if f.name in PROMPTS))):
        print(name, st, flush=True)
