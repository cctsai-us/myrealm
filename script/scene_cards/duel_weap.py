"""Duel with exact weapons (owner: "why did you not fix the weapons"): 1) the two fighters are drawn EMPTY-HANDED by Z-Image + Fun ControlNet from my
two-fighter skeleton whose hands sit on the weapon lines (ai-02/3); 2) the jitte and naginata are drawn by code exactly on those lines (shape from
identity_lock, never guessed by a model); 3) Anima + mymaid25d 2.5D pass 0.45 blends them in, RMBG alpha (ai-02/1). New files. Args: out_dir seed..."""
import json, math, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT = Path(sys.argv[1]); SEEDS = [int(s) for s in sys.argv[2:]]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
M = json.load(open(DATA / "maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
B = json.load(open(DATA / "rift/bandits/bandit_01.json"))["identity_lock"]
W, H = 1536, 1024
NAG_END, NAG_BASE = (1110, 45), (740, 160)            # naginata pole: butt end -> blade collar (bandit's hands sit on this line)
def on_pole(x): return (x, round(NAG_BASE[1] + (NAG_END[1] - NAG_BASE[1]) * (x - NAG_BASE[0]) / (NAG_END[0] - NAG_BASE[0])))
JIT_GRIP, JIT_TIP = (622, 216), (800, 120)            # jitte: butt of the red grip (in maid's right fist) -> iron tip, crossing the pole
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear
MAID = [(530, 270), (500, 330), (470, 340), (570, 255), (650, 200), (530, 335), (575, 395), (600, 330), (460, 560), (380, 700), (300, 880),
        (510, 560), (600, 680), (610, 880), (540, 262), (525, 258), (505, 265), None]
BAND = [(990, 260), (1020, 320), (1050, 330), (1040, 225), on_pole(980), (990, 330), (950, 235), on_pole(880), (1060, 560), (1150, 700), (1230, 890),
        (1010, 560), (930, 690), (900, 890), (980, 250), (995, 248), None, (1015, 255)]
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def pose_img():
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im)
    for P in (MAID, BAND):
        for i, (a, b) in enumerate(LIMBS):
            if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=10)
        for i, p in enumerate(P):
            if p: d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=COL[i])
    return im
def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def weapons(im):
    """Draw both weapons on top of the empty-handed fighters (4x supersampled for clean edges)."""
    S = 4; L = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    sc = lambda p: (p[0] * S, p[1] * S)
    # naginata: dark wooden pole, gold collar, one gently curved steel blade continuing past the collar
    d.line([sc(NAG_END), sc(NAG_BASE)], fill=(92, 52, 30, 255), width=11 * S); d.line([sc(lerp(NAG_END, NAG_BASE, .02)), sc(lerp(NAG_END, NAG_BASE, .98))], fill=(130, 80, 48, 255), width=3 * S)
    d.ellipse([sc((NAG_END[0] - 7, NAG_END[1] - 7)), sc((NAG_END[0] + 7, NAG_END[1] + 7))], fill=(176, 141, 60, 255))
    dx, dy = NAG_BASE[0] - NAG_END[0], NAG_BASE[1] - NAG_END[1]; n = math.hypot(dx, dy); ux, uy = dx / n, dy / n; px, py = -uy, ux
    c0 = NAG_BASE; d.line([sc(lerp(NAG_END, NAG_BASE, .95)), sc(c0)], fill=(176, 141, 60, 255), width=15 * S)
    edge, back = [], []
    for k in range(21):
        t = k / 20; L_ = 190 * t; bend = 38 * t * t; w_ = 15 * (1 - t) + 2
        cx, cy = c0[0] + ux * L_ + px * bend, c0[1] + uy * L_ + py * bend
        edge.append(sc((cx - px * w_ * .3, cy - py * w_ * .3))); back.append(sc((cx + px * w_, cy + py * w_)))
    d.polygon(edge + back[::-1], fill=(205, 212, 220, 255)); d.line(edge, fill=(245, 248, 252, 255), width=2 * S)
    # jitte: red wrapped grip, small hook prong near the handle, iron rod to the tip
    g1 = lerp(JIT_GRIP, JIT_TIP, .30); d.line([sc(JIT_GRIP), sc(g1)], fill=(170, 30, 30, 255), width=13 * S)
    for k in range(1, 6): a = lerp(JIT_GRIP, g1, k / 6); d.line([sc((a[0] - 4, a[1] - 6)), sc((a[0] + 4, a[1] + 6))], fill=(110, 15, 15, 255), width=2 * S)
    d.line([sc(g1), sc(JIT_TIP)], fill=(70, 74, 80, 255), width=8 * S); d.line([sc(g1), sc(JIT_TIP)], fill=(150, 156, 164, 255), width=2 * S)
    jx, jy = JIT_TIP[0] - JIT_GRIP[0], JIT_TIP[1] - JIT_GRIP[1]; jn = math.hypot(jx, jy); jux, juy = jx / jn, jy / jn; jpx, jpy = -juy, jux
    h0 = lerp(JIT_GRIP, JIT_TIP, .36); h1 = (h0[0] + jpx * 18, h0[1] + jpy * 18); h2 = (h1[0] + jux * 34, h1[1] + juy * 34)
    d.line([sc(h0), sc(h1), sc(h2)], fill=(70, 74, 80, 255), width=6 * S, joint="curve")
    L = L.resize((W, H), Image.LANCZOS); out = im.convert("RGBA"); out.alpha_composite(L); return out.convert("RGB")
TXT = (f"Two people fighting each other in a dynamic close-combat action scene, full body, side view, both EMPTY-HANDED with clenched fists as if gripping a weapon, no weapons at all. "
       f"On the left a young adult Japanese woman, {M['hair']}, {M['headwear']}, {M['outfit']}, lunging forward with her right fist raised to block. "
       f"On the right a male bandit, {B['hair']}, {B['headwear']}, wearing a {B['mask']}, {B['outfit']}, leaning in with both fists raised together as if pushing a long pole down at her. "
       "Japan 1582, plain white background, anime game art, detailed, general audience. No sword, no katana, no belt sword, no weapon.")
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"posew_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.95, "image": ["50", 0]}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duelw"}}}
        raw = run("comfyui_image", g, "ai-02/3", {f"posew_{seed}.png": b64(pose_img())}).convert("RGB"); raw.save(OUT / f"duelw_empty_s{seed}.png")
        armed = weapons(raw); armed.save(OUT / f"duelw_armed_s{seed}.png"); log(seed, "armed ok")
        a = tpl("new_maid")
        a["5"]["inputs"]["text"] = ("mymaid25d, two people fighting, a young woman with brown low twin ponytails and white headband blocking with a short iron jitte with red grip, "
                                    "a masked male bandit pressing a naginata pole with curved blade against it, dynamic action, full body, white background")
        a["6"]["inputs"]["text"] = "photo, lowres, blurry, extra limbs, katana, sword, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair"
        a["8"]["inputs"]["seed"] = seed + 1; a["10"]["inputs"]["filename_prefix"] = "duelw25"
        a["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dw25_{seed}.png"}}; a["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a["8"]["inputs"]["latent_image"] = ["21", 0]; a["8"]["inputs"]["denoise"] = 0.45; del a["7"]
        a["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        a["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a, "ai-02/1", {f"dw25_{seed}.png": b64(armed)}).save(OUT / f"duelw_final_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
pose_img().save(OUT / "duelw_skeleton.png"); weapons(Image.new("RGB", (W, H), "white")).save(OUT / "duelw_weapons_only.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
