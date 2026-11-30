"""Duel v12w step 1 (coordinator: BS composition, weapons drawn into the control): thief leaping down-slash, maid low jitte block.
Control = my two-person COCO-18 skeleton PLUS the two weapons drawn as thick white shapes (jitte: short rod + side prong; naginata: long pole +
curved blade). Variant P = one combined control image; variant C = skeleton control 0.7 chained with a weapons-only control 0.5.
Z-Image-Turbo + Fun ControlNet Union, comfyui_image, no LoRA -> no gpu_id. Args: out_dir variant seed..."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, VAR, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
W, H = 1216, 1152
TXT = ("Two people fighting in one scene, full body, side view, dramatic dynamic action, anime game key art, strong diagonal composition. "
       "On the right: a Japanese man in a smooth white full-face mask, dark indigo headband, messy black hair, blue-green kosode, white trousers with green knee patches, shin wraps, straw sandals, "
       "LEAPING through the air toward the left, both feet off the ground, both hands gripping a NAGINATA: a long wooden pole with one curved single-edged blade at its far end, "
       "chopping it down at her. On the left: a young adult Japanese woman with brown hair in two low twin ponytails, white hachimaki headband, light blue-white kosode, orange sash, shin wraps, sandals, "
       "dropped low in a deep lunge, her RIGHT arm alone raised in front of her face holding a JITTE upright in one fist, the jitte pointing straight up and crossing the naginata pole like an X, her hand clearly below the pole and not touching it: a SHORT iron rod only about forearm length with one small side hook prong near its red wrapped grip, her left arm flung back behind her for balance, left hand empty, "
       "the naginata pole lands on her jitte just below the curved blade, a small spark at the contact. Each person holds exactly one weapon, no swords, no katana. "
       "Sleeves and hair flowing, ground shadows, plain white background, general audience.")
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear; ground y=1090
SK = [[(400, 575), (390, 640), (430, 650), (470, 600), (500, 548), (350, 650), (285, 700), (220, 740), (420, 830), (560, 870), (600, 1090),
       (370, 830), (320, 1000), (200, 1090), (410, 563), (396, 563), None, (375, 575)],               # maid: low lunge, both hands up holding jitte
      [(810, 235), (835, 305), (795, 322), (745, 330), (722, 322), (885, 318), (770, 405), (622, 382), (870, 560), (800, 660), (880, 780),
       (920, 560), (990, 650), (1070, 760), (800, 223), (818, 223), (850, 235), None]]                # bandit: airborne, hands on pole
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def weapons(d):
    d.line([(770, 290), (722, 322), (622, 382), (480, 460)], fill="white", width=12)                   # naginata pole: short butt past rear hand -> hands -> blade base
    d.polygon([(482, 454), (440, 462), (400, 462), (360, 452), (335, 440), (365, 470), (405, 478), (445, 476), (484, 468)], fill="white")  # curved blade, sweeping left above her head
    d.line([(492, 562), (552, 408)], fill="white", width=11)                                           # jitte rod (grip at right, tip left)
    d.line([(503, 532), (522, 524), (532, 498)], fill="white", width=7)                                # jitte side hook prong near grip
def skel(with_skel=True, with_weap=True):
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im)
    if with_skel:
        for P in SK:
            for i, (a, b) in enumerate(LIMBS):
                if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=12)
            for i, p in enumerate(P):
                if p: d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=COL[i])
    if with_weap: weapons(d)
    return im
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"w12a_{VAR}_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.7, "image": ["50", 0]}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duel12w"}}}
        imgs = {f"w12a_{VAR}_{seed}.png": b64(skel(True, VAR == "P"))}
        if VAR == "C":   # chain a weapons-only control after the skeleton control
            g["51"] = {"class_type": "LoadImage", "inputs": {"image": f"w12b_{seed}.png"}}
            g["54"] = {"class_type": "ZImageFunControlnet", "inputs": {"model": ["53", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.5, "image": ["51", 0]}}
            g["8"]["inputs"]["model"] = ["54", 0]; imgs[f"w12b_{seed}.png"] = b64(skel(False, True))
        run("comfyui_image", g, "ai-02/3", imgs).convert("RGB").save(OUT / f"{VAR}_s{seed}.png"); log(VAR, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(VAR, seed, "failed", type(e).__name__, str(e)[:200])
skel().save(OUT / "ctrl_P.png"); skel(False, True).save(OUT / "ctrl_weapons.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
