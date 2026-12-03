"""Scene worker (doc/scene_rules.md): pops render:scene jobs (controller/era_review.regen_event, with the 3 active scene workflows
inside) and makes each page's 9:16 picture: base crop -> Qwen-Edit clean -> Anima+mymaid25d img2img -> RealESRGAN -> darken -> register.
python -m worker.scene [--once] [--seed N]   (--seed only for tests: the same seed for every page, recorded)"""
import base64, copy, io, json, logging, os, random, sys, time        # job, graphs, bytes, records, log, env, seed, argv, time
import numpy as np                                                   # darken ramp
import httpx                                                         # admin API (data, base photo, register)
from PIL import Image                                                # crop, resize
from controller import asset                                         # ASSET_ROOT
from controller.era_review import SCENE_QUEUE                        # "render:scene" (named in one place)
from core.redis import get_redis                                     # the queue
from provider import gpu_mgmt                                        # the only way to the GPUs

log = logging.getLogger("scene")                                     # journal
WAIT_S = float(os.getenv("RENDER_WAIT_S", "1800"))                   # a job may queue behind other projects
API = httpx.Client(base_url=os.getenv("MYREALM_API_URL", "http://127.0.0.1:4800").rstrip("/") + "/api/v1/admin",
                   headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120, follow_redirects=True)   # this project's API
STEPS = ("scene_edit", "scene_25d", "scene_upscale")                 # the 3 active workflows in every job


def graph(wf: dict) -> dict:                                         # a workflow's ComfyUI graph, fresh, without notes
    g = copy.deepcopy(wf["graph"].get("graph", wf["graph"]))         # edit / 25d wrap it in {_comment, graph}; upscale does not
    for n in g.values():
        if isinstance(n, dict):
            n.pop("_note", None)                                     # notes are not for ComfyUI
    return g


def b64(im: Image.Image) -> str:                                     # PIL -> base64 PNG for gpu_mgmt
    b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()


def gpu(wf: dict, g: dict, im: Image.Image) -> tuple[Image.Image, str]:   # one gpu_mgmt job -> (picture, job id)
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": {"in.png": b64(im)}}, WAIT_S, gpu_id=wf["gpu_id"])
    return Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGB"), o["job_id"]


def page(job: dict, ev: dict, pg: dict, seed: int) -> str:           # one page -> registered picture; returns its path
    ed, an, up = (job["workflows"][s] for s in STEPS)                # edit, 2.5D, upscale workflows
    s, sp = pg["scene"], ev.get("scene_prompt") or {}                # page scene; event prompts
    if not (s.get("edit") or "").strip():                            # owner 12-01: a real photo needs the card's edit
        raise ValueError(f"page {pg['id']}: scene.edit is empty")    # job fails, no GPU spent
    base = Image.open(io.BytesIO(API.get(f"/assets/{s['base_asset_id']}/file").raise_for_status().content)).convert("RGB")
    W, H = base.size; w = min(W, H * 9 // 16); h = w * 16 // 9      # biggest 9:16 box (rule 5)
    small = base.crop(((W - w) // 2, (H - h) // 2, (W + w) // 2, (H + h) // 2)).resize(tuple(an["config"]["size"]), Image.LANCZOS)
    steps = []                                                       # what each step did (record)
    g = graph(ed); g["21"]["inputs"]["image"] = "in.png"; del g["22"]   # image 1 only (rule 6)
    for n in ("5", "6"):
        g[n]["inputs"].pop("image2", None)                           # both encoders without image 2
    g["5"]["inputs"]["prompt"] = " ".join(x for x in (ed["config"]["clean"], s.get("edit") or "") if x)   # clean + page edit
    g["7"]["inputs"].update(width=small.width, height=small.height); g["8"]["inputs"]["seed"] = seed
    g["10"]["inputs"]["filename_prefix"] = "scene"                   # edit graph: name the ComfyUI output (not __PREFIX__)
    clean, j1 = gpu(ed, g, small); steps.append({"step": "scene_edit", "source": ed["source"], "job": j1, "prompt": g["5"]["inputs"]["prompt"]})
    pos = ", ".join(x for x in (an["config"]["style"], sp.get("common"), s.get("prompt")) if x)   # rule 10: never the maid LoRA trigger word (owner 11-29)
    neg = ", ".join(x for x in (an["config"]["negative_base"], sp.get("negative")) if x)   # rule 11
    den = s.get("denoise") or an["config"]["denoise"]                # rule 7
    g = graph(an); g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = pos, neg; g["20"]["inputs"]["image"] = "in.png"
    if "lora_strength" in an["config"]:                              # owner 11-30: scenes use no maid LoRA (it paints people) -> 0
        g["4"]["inputs"]["strength_model"] = an["config"]["lora_strength"]
    g["8"]["inputs"].update(denoise=den, seed=seed + 1)              # img2img on the cleaned photo
    g["10"]["inputs"]["filename_prefix"] = "scene"                   # 25d graph: same
    p25, j2 = gpu(an, g, clean.resize(small.size))
    steps.append({"step": "scene_25d", "source": an["source"], "job": j2, "positive": pos, "negative": neg, "denoise": den, "size": an["config"]["size"]})
    g = graph(up); g["1"]["inputs"]["image"] = "in.png"; g["4"]["inputs"].update(width=job["size"][0], height=job["size"][1])
    big, j3 = gpu(up, g, p25); steps.append({"step": "scene_upscale", "source": up["source"], "job": j3})
    dk = up["config"]["darken"]; a = np.asarray(big, dtype=np.float32); y = np.arange(a.shape[0]) / a.shape[0]   # rule 8
    t = np.clip((y - dk["from"]) / (dk["to"] - dk["from"]), 0, 1); t = t * t * (3 - 2 * t)   # smooth ramp
    big = Image.fromarray(np.clip(a * (1 - (1 - dk["factor"]) * t)[:, None, None], 0, 255).astype(np.uint8))
    out = asset.root() / "scenes" / job["era"] / ev["id"]; out.mkdir(parents=True, exist_ok=True)
    png = out / f"{pg['id']}_{job['id'][-8:]}_s{seed}.png"           # rule 1: job id + seed in the name -> a new file per job
    with open(png, "xb") as fh:                                      # "xb": fails if it exists, never overwrites
        big.save(fh, "PNG")
    with open(png.with_suffix(".json"), "x", encoding="utf-8") as fh:   # record, same rule
        fh.write(json.dumps({"job": job["id"], "seed": seed, "base": s["base_asset_id"], "steps": steps,
                             "darken": dk, "at": int(time.time() * 1000)}, ensure_ascii=False, indent=1))
    if os.getenv("SCENE_HOLD"):                                      # owner 11-29: checked at full size before it is registered
        return str(png) + " HELD"
    API.post(f"/eras/{job['era']}/pages/{pg['id']}/scene", json={"path": str(png)}).raise_for_status()   # rule 9: pending
    return str(png)


def main() -> None:                                                  # the loop (as worker/render.py)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    once = "--once" in sys.argv                                      # one job then stop
    fixed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else None   # tests only
    while True:
        item = get_redis().blpop(SCENE_QUEUE, timeout=30)            # wait for a job
        if item:
            job = json.loads(item[1]); d = API.get(f"/eras/{job['era']}/data").raise_for_status().json()
            ev = next(e for s in d["sites"] for e in s["events"] if e["id"] == job["event_id"])   # its event
            for pg in (p for p in ev["pages"] if p["id"] in job["page_ids"]):   # its pages
                if pg.get("status") == "approved":                   # owner approved it after the job was queued: never replace
                    log.info("page %s skipped: approved", pg["id"]); continue
                try:
                    log.info("page %s ok %s", pg["id"], page(job, ev, pg, fixed or random.randrange(1, 2**31)))
                except Exception as e:  # noqa: BLE001 - one bad page must not stop the others
                    log.warning("page %s failed: %s", pg["id"], type(e).__name__)   # type only, never values
        if once and item:
            return                                                   # --once: one job


if __name__ == "__main__":
    main()                                                           # python -m worker.scene
