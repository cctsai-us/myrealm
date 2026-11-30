"""Owner 2026-11-26 "now": redo bandit_01 and the maid following era.json (race, dress_code, battle_suits, weapon_pool).
Each step pinned to the card that holds its model: Anima ai-02/2 (comfyui_anima), Qwen-Edit ai-02/0 + ai-02/1 (comfyui_edit),
FaceSegment ai-02/3 (comfyui_image). Every Qwen-Edit result gets the Anima 2.5D pass. Each job sent once.
Args: which(bandit|maid) out_dir"""
import base64, copy, io, json, os, sys, time
from pathlib import Path
import httpx, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
WHICH, OUT = sys.argv[1], Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
ERA = json.load(open("/home/cctsai/dev/myrealm/backend/data/eras/honnoji_1582/era.json"))
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render"); REF = Path("/home/cctsai/dev/myrealm/script/scene_cards/bandits/mask_cut_ref.png")
EDIT = None   # any edit card
_dc = ERA.get("dress_code") or ERA.get("outfit", {}).get("dress_code") or {}           # era.json moved dress_code -> outfit (other session, 2026-11-26)
DRESS = f"{_dc.get('rule', '')}" if isinstance(_dc, dict) else ""; NEG = ("lowres, bad anatomy, bad hands, extra fingers, text, watermark, worst quality, low quality, nsfw, multiple people, blood, flat colors, "
       + (_dc.get("negative", "") if isinstance(_dc, dict) else "") + ", " + ERA.get("race", {}).get("negative", ""))
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def run(kind, g, gpu, imgs=None, wait_s=1800):
    base, h = os.environ["GPU_MGMT_URL"].rstrip("/"), {"X-Api-Key": os.environ["GPU_MGMT_KEY"]}
    body = {"kind": kind, "input": {"workflow": g, **({"images": imgs} if imgs else {})}}
    if gpu: body["gpu_id"] = gpu
    jid = httpx.post(f"{base}/jobs", json=body, headers=h, timeout=240).raise_for_status().json()["id"]; log("job", jid, kind, gpu or "any")
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        try: j = httpx.get(f"{base}/jobs/{jid}", params={"wait": 55}, headers=h, timeout=70).raise_for_status().json()
        except httpx.HTTPError: time.sleep(5); continue
        if j["status"] == "done":                                    # new gpu_mgmt: files are downloaded by url (old: b64 inline)
            f0 = j["output"]["files"][0]
            if f0.get("b64"): return Image.open(io.BytesIO(base64.b64decode(f0["b64"])))
            r = httpx.get(base + f0["url"], headers=h, timeout=300); r.raise_for_status(); return Image.open(io.BytesIO(r.content))
        if j["status"] in ("failed", "expired", "cancelled"): raise RuntimeError(f"job {j['status']}: {str(j.get('error'))[:200]}")
    raise RuntimeError("timeout")
def b64(im): b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def flat(im): im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); return bg.convert("RGB")
def tpl(n):
    g = copy.deepcopy(json.loads((TPL / f"{n}.json").read_text())["graph"])
    for v in g.values(): v.pop("_note", None)
    return g
RMBG = lambda s: {"class_type": "RMBG", "inputs": {"image": [s, 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
       "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
def anima(prompt, seed, src=None, denoise=1.0, alpha=True):
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {prompt}, {DRESS}, full body, white background, 2.5D semi-realistic anime illustration"
    g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "chain"; imgs = None
    if src is not None:
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"ch_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = denoise; del g["7"]; imgs = {f"ch_{seed}.png": b64(flat(src).resize((832, 1216)))}
    if alpha: g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]
    return run("comfyui_anima", g, "ai-02/2", imgs)
def edit(src, prompt, seed, size=None, ref=None, noise_mask=None):
    g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = f"ed_{seed}.png"; imgs = {f"ed_{seed}.png": b64(flat(src))}
    if ref is not None: g["22"]["inputs"]["image"] = f"edr_{seed}.png"; imgs[f"edr_{seed}.png"] = b64(ref)
    else:
        del g["22"]
        for n in ("5", "6"): g[n]["inputs"].pop("image2")
    g["5"]["inputs"]["prompt"] = prompt; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "ched"
    w, h = size or src.size; g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = w, h
    if noise_mask is not None:
        g["40"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}}
        g["41"] = {"class_type": "LoadImageMask", "inputs": {"image": f"edm_{seed}.png", "channel": "red"}}; imgs[f"edm_{seed}.png"] = b64(noise_mask.convert("RGB"))
        g["42"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["40", 0], "mask": ["41", 0]}}; g["8"]["inputs"]["latent_image"] = ["42", 0]; del g["7"]
    return run("comfyui_edit", g, EDIT, imgs)
def face_mask(src, seed):
    parts = ["Skin", "Nose", "Left-eye", "Right-eye", "Left-eyebrow", "Right-eyebrow", "Mouth", "Upper-lip", "Lower-lip"]
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fs_{seed}.png"}},
         "2": {"class_type": "FaceSegment", "inputs": {"images": ["1", 0], **{p: True for p in parts}, "process_res": 1216, "mask_blur": 0, "mask_offset": 0,
               "invert_output": False, "unload_model": False, "background": "Alpha", "background_color": "#222222"}},
         "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 2], "filename_prefix": "chfs"}}}
    m = np.asarray(run("comfyui_image", g, "ai-02/3", {f"fs_{seed}.png": b64(flat(src))}).convert("L").resize(src.size)) > 127
    lab, n = ndimage.label(m); f = lab == (1 + int(np.argmax(ndimage.sum(m, lab, range(1, n + 1)))))
    f = ndimage.binary_fill_holes(ndimage.binary_closing(f, iterations=3)); rows = f.sum(1); ys = np.nonzero(rows)[0]
    peak = ys.min() + int(np.argmax(rows[ys.min():ys.max() + 1])); cut = next((y for y in range(peak, ys.max() + 1) if rows[y] < 0.6 * rows[peak]), ys.max() + 1); f[cut:] = False
    return Image.fromarray((f * 255).astype("uint8")).filter(ImageFilter.MaxFilter(5))
def wear_mask(src, fm, seed):
    ys, xs = np.nonzero(np.asarray(fm) > 20); W, H = src.size
    cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2; side = int(max(np.ptp(xs), np.ptp(ys)) * 2.2)
    x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2); box = (x0, y0, min(W, x0 + side), min(H, y0 + side))
    head = flat(src).crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
    new = edit(head, "The person in image 1 is wearing exactly the mask shown in image 2: the same smooth flat white mask with no sculpted nose or cheekbones, "
               "the same narrow slanted eye slits with a faint blue glow, the same thin straight mouth line, the same thin gold crack from the top edge down through "
               "the right eye to the lower cheek. The mask covers the whole face from under the hair or headband to just below the chin, with a clean outline. "
               "Everything outside the face stays exactly as in image 1.", seed, (1024, 1024), Image.open(REF).convert("RGB"), hm)
    back = new.convert("RGB").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    res = src.convert("RGBA").copy(); res.paste(back.convert("RGBA"), box[:2], fm.crop(box).filter(ImageFilter.GaussianBlur(1.0))); return res
def save(im, name): p = OUT / name; im.save(p); log(name, "ok"); return im
try:
    if WHICH == "bandit":
        P = ("1man, solo, Japanese man, 44-year-old middle-aged, visible nasolabial folds, crow's feet, very skinny bony build, tall, cold expressionless stare, "
             "short messy jet-black hair, dark indigo tenugui headband tied around the forehead with the knot at the side, tanned skin, "
             "patched moss-green farmer's kosode tucked up at the knees over loose momohiki cotton work trousers, white shin wraps, straw waraji sandals")
        base = Image.open(OUT / "b01_person.png") if (OUT / "b01_person.png").exists() else save(anima(P + ", standing, front view", 1583021), "b01_person.png")  # step 1 (reuse)
        fm = Image.open(OUT / "b01_facemask.png").convert("L") if (OUT / "b01_facemask.png").exists() else save(face_mask(base, 1583002), "b01_facemask.png")
        masked = save(wear_mask(base, fm, 1583003), "b01_masked_flat.png")
        PM = P.replace("cold expressionless stare, ", "") + ", wearing a smooth flat white full-face mask with narrow slanted blue-glowing eye slits, thin mouth line and a thin gold crack through the right eye"
        masked25 = save(anima(PM + ", standing, front view", 1583004, masked, 0.35), "b01_masked.png")
        fight = edit(masked25.resize((832, 1216)), "Change only the pose: the masked man in image 1 lunges into an aggressive fighting stance facing left, holding a naginata "
                     "(a long wooden pole with one single gently curved blade at the end) in both hands. Keep the same mask, headband, hair, clothes, colours, full body, white background.", 1583005)
        save(anima(PM + ", aggressive fighting stance facing left holding a naginata polearm with a single curved blade", 1583006, fight, 0.45), "b01_fight_naginata.png")
    else:
        suit = ERA["battle_suits"][0]["en"]
        src = Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/assets/maids/01a211aa-8d77-77c3-bb92-7e519576e672/new_maid_01a211aa-8d96-7fe1-85c1-5191a73451ea.png")
        dressed = edit(flat(src), f"Dress the woman in image 1 in a {suit}. Fully covered, ankle-length kosode. Keep her face, hair, hairstyle, body, pose, white background and art style. Full body.", 1583011)
        P = "1girl, solo, young woman with brown hair in low twin ponytails, " + suit
        suit25 = save(anima(P + ", standing, front view", 1583012, dressed, 0.5), "maid_suit.png")
        fight = edit(suit25.resize((832, 1216)), "Change only the pose: the woman in image 1 takes a martial-arts fighting stance facing right, holding a jitte (a short iron truncheon "
                     "about forearm length with one small side hook prong near the handle) raised in guard. Keep the same face, hair, clothes, colours, full body, white background.", 1583013)
        save(anima(P + ", martial arts fighting stance facing right holding a short iron jitte truncheon", 1583014, fight, 0.45), "maid_fight_jitte.png")
except Exception as e:  # noqa: BLE001
    log(WHICH, "failed", type(e).__name__, str(e)[:250])
log("DONE")
