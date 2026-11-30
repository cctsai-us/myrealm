"""Owner 2026-11-26 "I WANT TO SEE WEAPON IMAGES" + "I AM NOT SEEING BANDIT MASK": one picture per weapon in the 1582 weapon pools
(Z-Image-Turbo, comfyui_image, pinned to ai-02/3 and ai-01/3 alternately) and the 5 mask levels made from the real old mask
(Qwen-Image-Edit-2511, comfyui_edit, ai-02/0 and ai-02/1). RMBG alpha. At most 4 jobs in flight; each job sent once. Args: out_dir mask_ref"""
import base64, copy, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
OUT, REF = Path(sys.argv[1]), Path(sys.argv[2])
def run_pinned(kind, payload, gpu_id, wait_s=1800):
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    jid = httpx.post(f"{base}/jobs", json={"kind": kind, "gpu_id": gpu_id, "input": payload}, headers=h, timeout=60).raise_for_status().json()["id"]
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try: j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError: time.sleep(5); continue
        if j["status"] == "done": return j["output"]
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}")
    raise RuntimeError("timeout")
RMBG = lambda src: {"class_type": "RMBG", "inputs": {"image": [src, 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
       "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
site = json.load(open("/home/cctsai/dev/myrealm/backend/data/eras/honnoji_1582/sites/01_azuchi/site.json"))
ws = {}
for d in sorted(Path("/home/cctsai/dev/myrealm/backend/data/eras/honnoji_1582/sites").iterdir()):
    for w in json.load(open(d / "site.json"))["weapon_pool"]: ws[w["id"]] = w["en"]
STYLE = "2.5D semi-realistic anime game item illustration, single object, centered, whole object visible, plain white background, soft studio lighting, detailed, no text, no hands, no person"
def weapon_job(i, wid, en):
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
         "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
         "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
         "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
         "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": f"{en}, Japan 1582, {STYLE}"}},
         "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
         "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
         "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
               "seed": 1582900 + i, "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
         "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}}, "30": RMBG("9"),
         "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": f"weapon_{wid}"}}}
    return f"weapon_{wid}", "comfyui_image", ("ai-02/3", "ai-01/3")[i % 2], g, None
LEVELS = [("blank", "Keep this exact mask unchanged: smooth white."),
          ("black", "Make this exact mask glossy black instead of white; keep its shape, the gold crack, the blue glowing eye slits and the mouth line."),
          ("crimson", "Make this exact mask deep crimson red instead of white; keep its shape, the gold crack, the blue glowing eye slits and the mouth line."),
          ("fox", "Turn this mask into a white Japanese kitsune fox mask with pointed ears and red markings, keeping the same gold crack from the top through the right eye and the blue glowing eye slits."),
          ("oni", "Turn this mask into a red Japanese oni demon mask with two short horns and fierce brows, keeping the same gold crack from the top through the right eye and the blue glowing eye slits.")]
def mask_job(i, lid, text):
    g = copy.deepcopy(json.loads(open("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read())["graph"])
    for v in g.values(): v.pop("_note", None)
    g["21"]["inputs"]["image"] = "lvl_mask_ref.png"; del g["22"]
    for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["5"]["inputs"]["prompt"] = text + " Single mask object, front view, centered, plain white background, 2.5D semi-realistic game item illustration."
    g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = 1024; g["8"]["inputs"]["seed"] = 1582950 + i
    g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]; g["10"]["inputs"]["filename_prefix"] = f"mask_{lid}"
    return f"mask_{lid}", "comfyui_edit", ("ai-02/0", "ai-02/1")[i % 2], g, {"lvl_mask_ref.png": base64.b64encode(REF.read_bytes()).decode()}
JOBS = [mask_job(i, *l) for i, l in enumerate(LEVELS)] + [weapon_job(i, w, e) for i, (w, e) in enumerate(ws.items())]
JOBS = [j for pair in zip(JOBS[:5], JOBS[5:10]) for j in pair] + JOBS[10:]
def run(job):
    name, kind, gpu, g, imgs = job; t = time.time()
    try:
        out = run_pinned(kind, {"workflow": g, **({"images": imgs} if imgs else {})}, gpu)
        (OUT / f"{name}.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print(f"{name} ok {gpu} {time.time() - t:.0f}s", flush=True)
    except Exception as e:  # noqa: BLE001
        print(name, "failed", type(e).__name__, str(e)[:150], flush=True)
with ThreadPoolExecutor(4) as ex:
    list(ex.map(run, JOBS))
print("DONE", flush=True)
