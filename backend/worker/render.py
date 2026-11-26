"""Render worker (owner 2026-11-24): pops jobs that controller/outfit_render.py queued in Redis and runs each through
gpu_mgmt (kind comfyui_image): "outfit" = Qwen-Image-Edit on her approved picture (templates/render/outfit_edit.json),
"new_maid" = Anima + our LoRA txt2img (templates/render/new_maid.json). Saves the picture under
ASSET_ROOT/maids/<maid_id>/ and registers it as a pending asset through the admin API. One job at a time.
Run: python ../script/env_run.py ../envs/.env.dev python -m worker.render  [--once]"""
import base64                                                        # gpu_mgmt returns files as base64
import copy                                                          # one fresh graph per job
import json                                                          # queue entries, templates
import logging                                                       # journal output
import os                                                            # settings from env
import random                                                        # seed per job
import shutil                                                        # copy pictures into ComfyUI's input
import sys                                                           # --once
from pathlib import Path                                             # files

import httpx                                                         # admin API

from controller import asset                                         # ASSET_ROOT
from controller.outfit_render import CURRENT, FAILED, QUEUE          # the Redis keys (named in one place)
from core.redis import get_redis                                     # the queue
from provider import gpu_mgmt                                        # the only way to the GPUs

log = logging.getLogger("render")                                    # logger
TEMPLATES = Path(__file__).resolve().parents[1] / "data" / "templates" / "render"   # outfit_edit.json, new_maid.json
COMFY_INPUT = Path(os.getenv("COMFY_INPUT_DIR", str(Path.home() / "dev/ComfyUI/input")))   # LoadImage reads here
API = os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/")   # this project's API
WAIT_S = float(os.getenv("RENDER_WAIT_S", "1800"))                   # a job may queue behind other projects
MODEL = {"outfit": "qwen_image_edit_2511_lightning", "new_maid": "anima_merge+mymaid25d_anima_c_e3@0.5"}   # recorded per asset
STYLE = {"outfit": "outfit_edit", "new_maid": "mymaid25d"}           # recorded per asset (as the first 4 maids)


def template(name: str) -> dict:                                     # a graph template without its notes
    g = copy.deepcopy(json.loads((TEMPLATES / f"{name}.json").read_text(encoding="utf-8"))["graph"])   # fresh copy
    for node in g.values():                                          # every node
        node.pop("_note", None)                                      # notes are not for ComfyUI
    return g                                                         # ready to fill


def outfit_graph(job: dict, src_name: str, ref_name: str | None) -> dict:   # Qwen-Image-Edit, one maid's new outfit
    g = template("outfit_edit")                                      # the edit graph
    g["21"]["inputs"]["image"] = src_name                            # image 1: the maid
    g["5"]["inputs"]["prompt"] = job["prompt"]                       # the instruction
    if ref_name:                                                     # a uniform photo was given
        g["22"]["inputs"]["image"] = ref_name                        # image 2
    else:                                                            # text only
        del g["22"]                                                  # no image 2 node
        for n in ("5", "6"):                                         # both encoders
            g[n]["inputs"].pop("image2")                             # without image 2
    return g                                                         # ready


def new_maid_graph(job: dict) -> dict:                               # Anima + LoRA, a new maid's first picture
    g = template("new_maid")                                         # the txt2img graph
    g["5"]["inputs"]["text"] = job["prompt"]                         # trigger word + her looks + uniform
    g["6"]["inputs"]["text"] = job["negative"]                       # negative
    return g                                                         # ready


def run_one(job: dict) -> None:                                      # one job, one picture
    kind = job.get("kind", "outfit")                                 # jobs queued before "kind" existed are outfits
    src = COMFY_INPUT / f"outfit_{job['id']}_src{Path(job['src']).suffix}" if kind == "outfit" else None   # her picture
    ref = COMFY_INPUT / f"outfit_{job['id']}_ref{Path(job['ref']).suffix}" if job.get("ref") else None   # the photo
    try:
        if src:
            shutil.copyfile(job["src"], src)                         # into ComfyUI's input
        if ref:
            shutil.copyfile(job["ref"], ref)                         # into ComfyUI's input
        g = outfit_graph(job, src.name, ref.name if ref else None) if kind == "outfit" else new_maid_graph(job)   # by kind
        seed = random.randint(1, 2**31 - 1)                          # a new picture each time
        g["8"]["inputs"]["seed"] = seed                              # KSampler is node 8 in both graphs
        g["10"]["inputs"]["filename_prefix"] = f"{kind}_{job['id']}"  # traceable in ComfyUI's output
        out = gpu_mgmt.run("comfyui_image", {"workflow": g}, WAIT_S)  # waits for a GPU and the picture
        f = (out.get("files") or [{}])[0]                            # the one saved image
        if not f.get("b64"):                                         # nothing came back
            raise RuntimeError("no image in the result")
        d = asset.root() / "maids" / job["maid_id"]                  # her folder
        d.mkdir(parents=True, exist_ok=True)                         # first one: create it
        p = d / f"{kind}_{job['id']}.png"                            # one file per job
        p.write_bytes(base64.b64decode(f["b64"]))                    # saved
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=30,
                       json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
                             "model": MODEL[kind], "seed": seed, "style": STYLE[kind], "width": 832, "height": 1216})   # pending
        r.raise_for_status()                                         # registered
        log.info("job %s (%s) maid %s: registered", job["id"], kind, job["maid_id"])   # ids only
    finally:
        for tmp in (src, ref):                                       # input copies are not kept
            if tmp and tmp.exists():
                tmp.unlink()                                         # removed


def main() -> None:                                                  # the loop
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")   # journal lines
    once = "--once" in sys.argv                                      # one job then stop (tests, manual runs)
    while True:
        item = get_redis().blpop(QUEUE, timeout=30)                  # wait for a job
        if item is None:                                             # nothing queued
            if once:
                return                                               # --once: done
            continue                                                 # keep waiting
        job = json.loads(item[1])                                    # the job
        get_redis().set(CURRENT, json.dumps({"id": job["id"], "kind": job.get("kind", "outfit")}), ex=int(WAIT_S) + 120)   # "running" for the page
        try:
            run_one(job)                                             # do it
        except Exception as e:  # noqa: BLE001 - one bad job must not stop the worker
            get_redis().rpush(FAILED, json.dumps({**job, "error": type(e).__name__}))   # kept for the admin
            log.warning("job %s failed: %s", job["id"], type(e).__name__)   # type only, never values
        finally:
            get_redis().delete(CURRENT)                              # not running any more
        if once:
            return                                                   # --once: one job


if __name__ == "__main__":
    main()                                                           # python -m worker.render
