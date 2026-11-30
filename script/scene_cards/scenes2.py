"""Owner 2026-11-26 (myrealm_scene_cards_comfyui_v0.02.md): 3 Atago photos -> scene art in the maid style. Photos cropped to 9:19.5
(left/center/right) at 1290x2796, then Anima + mymaid25d LoRA img2img (templates/render/new_maid.json, denoise 0.45), 4 seeds each,
no people, no text. comfyui_anima pinned to ai-02/2 and ai-02/1, at most 4 jobs in flight, each sent once. Args: crops_dir out_dir"""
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
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}: {str(j.get('error'))[:150]}")
    raise RuntimeError("timeout")
COMMON = "anime background art, 2.5D semi-realistic painterly illustration, Japan 1582, Mount Atago, no people, no text, simple darker lower third"
PAGE = {"01": "misty mountain path through tall cedar and pine trees, early morning fog, soft light",
        "02": "old stone stairs on a mountain slope, autumn leaves, moss, quiet atmosphere",
        "03": "long stone stairs leading up to a mountain shrine gate, dusk, slightly ominous mood"}
NEG = "people, person, human, man, woman, girl, figure, silhouette, crowd, animal, text, letters, sign, watermark, logo, signature, lowres, worst quality, blurry, photo, photorealistic, modern buildings, power lines, cars"
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render/new_maid.json")
def job(args):
    i, src, seed = args; no = src.name.split("_")[2]; name = src.name.replace("_src.png", f"_s{seed}.png")
    g = copy.deepcopy(json.loads(TPL.read_text())["graph"])
    for v in g.values(): v.pop("_note", None)
    g["5"]["inputs"]["text"] = f"mymaid25d, {PAGE[no]}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"sc_{seed}_{i}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.45; g["8"]["inputs"]["seed"] = seed; del g["7"]
    g["10"]["inputs"]["filename_prefix"] = "scn2"
    t = time.time()
    try:
        b = io.BytesIO(); Image.open(src).convert("RGB").resize((864, 1872), Image.LANCZOS).save(b, "PNG")
        im = run(g, ("ai-02/2", "ai-02/1")[i % 2], {f"sc_{seed}_{i}.png": base64.b64encode(b.getvalue()).decode()})
        im.convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / name); print(time.strftime("%H:%M:%S"), name, "ok", f"{time.time() - t:.0f}s", flush=True)
    except Exception as e:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), name, "failed", type(e).__name__, str(e)[:150], flush=True)
srcs = sorted(CROPS.glob("atago_scene_*_src.png")); jobs = [(k, s, 1582400 + j) for k, (s, j) in enumerate((s, j) for j in range(4) for s in srcs)]
with ThreadPoolExecutor(4) as ex:
    list(ex.map(job, jobs))
print("DONE", flush=True)
