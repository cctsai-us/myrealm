"""Duel v9 (owner's composition): bandit right chops down with the naginata, blade end toward the maid; maid left holds the jitte horizontal
overhead, stopping the pole just behind the blade; her other fist at her chest; both on one ground line (y=900), same scale. Step 1: my
two-fighter skeleton (+ optional weapon lines) -> Z-Image-Turbo + Fun ControlNet Union on ai-02/3. Args: out_dir variant(pose|weap) seed..."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, VAR, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
M = json.load(open(DATA / "figures/maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
B = json.load(open(DATA / "figures/rift/bandits/bandit_01.json"))["identity_lock"]
W, H, GROUND = 1536, 1024, 900
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear
MAID = [(585, 318), (555, 385), (595, 392), (650, 300), (640, 205), (510, 398), (520, 485), (585, 455), (580, 600), (640, 745), (670, GROUND),
        (520, 600), (470, 745), (430, GROUND), (595, 308), (580, 306), None, (555, 312)]          # faces right; right hand overhead, left fist at chest
BAND = [(985, 300), (1010, 368), (965, 378), (905, 345), (845, 290), (1060, 385), (1010, 410), (945, 345), (960, 610), (900, 750), (870, GROUND),
        (1040, 610), (1100, 750), (1135, GROUND), (975, 290), (990, 288), (1015, 295), None]       # faces left; both hands on the pole, chopping down
JITTE = [(575, 205), (720, 205)]; HOOK = [(605, 205), (612, 228)]                                  # horizontal over her head
POLE = [(1080, 395), (680, 205)]; BLADE = [(680, 205), (560, 160)]                                 # pole meets the jitte just behind the blade
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def pose_img(weapons=False, labels=False):
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im)
    if weapons or labels:
        d.line(POLE, fill=(140, 100, 60), width=12); d.line(BLADE, fill=(220, 220, 230), width=14)
        d.line(JITTE, fill=(170, 170, 180), width=9); d.line(HOOK, fill=(170, 170, 180), width=6)
    for P in (MAID, BAND):
        for i, (a, b) in enumerate(LIMBS):
            if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=10)
        for i, p in enumerate(P):
            if p: d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=COL[i])
    if labels:
        d.line([(0, GROUND + 8), (W, GROUND + 8)], fill=(90, 90, 90), width=2)
        for t, xy in (("maid (left): jitte overhead, left fist at chest", (300, 960)), ("bandit (right): naginata chop", (900, 960)),
                      ("contact: pole just behind blade", (600, 120)), ("same ground line", (40, 912))): d.text(xy, t, fill="white")
    return im
TXT = (f"Two people fighting, full body, side view, both standing on the same flat ground, same height scale. "
       f"On the left a young adult Japanese woman, {M['hair']}, {M['headwear']}, {M['outfit']}, facing right, in a low stance, holding a short iron jitte "
       f"horizontally above her head with her right hand to block, her left hand clenched in a fist in front of her chest, both hands clearly visible. "
       f"On the right a male bandit, {B['hair']}, {B['headwear']}, wearing a {B['mask']}, {B['outfit']}, facing left, chopping a naginata down at her with both hands on the wooden pole. "
       "The naginata pole, just behind its curved blade, hits the jitte above her head; the blade points past her head. "
       "Japan 1582, plain white background, 2.5D semi-realistic anime game art, detailed, general audience.")
if VAR == "weapj":                                                   # stress two separate weapons
    TXT = TXT.replace("The naginata pole,", "There are exactly two separate weapons: her short black iron jitte (shorter than her forearm, red grip, small hook) and his long naginata. The naginata pole,")
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"p9_{VAR}_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.9, "image": ["50", 0]}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duel9"}}}
        run("comfyui_image", g, None, {f"p9_{VAR}_{seed}.png": b64(pose_img(VAR in ("weap", "weapj")))}).convert("RGB").save(OUT / f"v9_{VAR}_s{seed}.png"); log(seed, VAR, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
pose_img(labels=True).save(OUT / "duel_v9_layout.png"); pose_img().save(OUT / "skel_pose.png"); pose_img(True).save(OUT / "skel_weap.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
