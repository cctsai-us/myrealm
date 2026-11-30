"""Owner 2026-11-26 "I want these 3 images applied with the art style ... look like drawing/painting instead of a real picture":
the 3 Atago photos (center 9:19.5 crop, originals untouched) redrawn as painted anime background art with the maid LoRA:
Anima + mymaid25d (new_maid.json) img2img at 864x1872, stronger denoise (0.62 and 0.72) and painting words; result scaled to
1290x2796, saved as NEW files. comfyui_anima pinned ai-02/2 and ai-02/1, each job sent once. Args: crops_dir out_dir"""
import base64, copy, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
from PIL import Image
CROPS, OUT = Path(sys.argv[1]), Path(sys.argv[2])
def run(g, gpu, imgs):
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": "comfyui_anima", "gpu_id": gpu, "input": {"workflow": g, "images": imgs}}, headers=h, timeout=120).raise_for_status().json()["id"]
    end = time.monotonic() + 3600
    while time.monotonic() < end:
        try: j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError: time.sleep(5); continue
        if j["status"] == "done": return Image.open(io.BytesIO(base64.b64decode(j["output"]["files"][0]["b64"])))
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")
STYLE = ("2.5D semi-realistic painted background, realistic lighting and depth, detailed textures rendered as a digital painting, "
         "subtle brush strokes, game key-art quality, not a photograph, Japan 1582, Mount Atago, no people, no text")
PAGE = {"01": "misty mountain path through tall cedar and pine trees, early morning fog, soft light",
        "02": "old stone stairs on a mountain slope, autumn leaves, moss, quiet atmosphere",
        "03": "long stone stairs leading up to a mountain shrine gate, late afternoon low golden sun, dramatic contrast, deep shadows under the trees, rich detailed stone, wood and leaf textures, slightly ominous mood"}
NEG = ("photo, photograph, photorealistic, realistic photo, camera, film grain, hdr, people, person, human, figure, crowd, animal, text, letters, sign, "
       "watermark, logo, lowres, worst quality, blurry, modern buildings, power lines, cars, mount fuji, snowy volcano")
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render/new_maid.json")
def job(a):
    i, no, den = a; src = CROPS / f"atago_scene_{no}_center_src.png"; name = f"atago_25d_{no}_center_v4graded_d{int(den * 100)}_{i}.png"
    g = copy.deepcopy(json.loads(TPL.read_text())["graph"])
    for v in g.values(): v.pop("_note", None)
    g["5"]["inputs"]["text"] = f"mymaid25d, {PAGE[no]}, {STYLE}"; g["6"]["inputs"]["text"] = NEG
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"pt_{no}_{i}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; g["8"]["inputs"]["seed"] = 1583850 + i; del g["7"]
    g["10"]["inputs"]["filename_prefix"] = "p25d"
    b = io.BytesIO(); Image.open(src).convert("RGB").resize((864, 1872), Image.LANCZOS).save(b, "PNG")
    t = time.time()
    try:
        im = run(g, ("ai-02/2", "ai-02/1")[i % 2], {f"pt_{no}_{i}.png": base64.b64encode(b.getvalue()).decode()})
        im.convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / name); print(time.strftime("%H:%M:%S"), name, "ok", f"{time.time() - t:.0f}s", flush=True)
    except Exception as e:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), name, "failed", type(e).__name__, str(e)[:150], flush=True)
JOBS = [(k, no, den) for k, (no, den) in enumerate([("03", 0.40), ("03", 0.44), ("03", 0.40), ("03", 0.44)])]   # owner: 02 too real, 01/03 too comic
with ThreadPoolExecutor(4) as ex:
    list(ex.map(job, JOBS))
print("DONE", flush=True)
