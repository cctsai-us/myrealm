"""Duel v10 step 1 (owner: "download all and try all"): single-person pose references for AnyPose (it fails with 2 people per image).
Per figure, my COCO-18 skeleton -> Z-Image-Turbo + Fun ControlNet Union (comfyui_image, no gpu_id: ai-02/3 + ai-01/3). Plain grey clothes, white bg.
Args: out_dir role(bandit|maid) seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, ROLE, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
W, H = 832, 1216
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear (x,y on 832x1216, ground y=1150)
SK = {"bandit": [(380, 250), (420, 330), (370, 345), (300, 250), (250, 160), (470, 350), (400, 250), (320, 175), (390, 640), (300, 840), (250, 1150),
                 (480, 640), (560, 850), (620, 1150), (365, 238), (390, 236), None, (412, 245)],     # faces left, both hands raised overhead, lunging chop
      "maid": [(470, 330), (430, 410), (490, 420), (560, 300), (560, 180), (370, 425), (360, 540), (450, 520), (470, 690), (560, 880), (600, 1150),
               (390, 690), (320, 880), (260, 1150), (480, 318), (462, 316), None, (430, 325)]}      # faces right, right hand overhead, left fist at chest
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def skel():
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im); P = SK[ROLE]
    for i, (a, b) in enumerate(LIMBS):
        if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=12)
    for i, p in enumerate(P):
        if p: d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=COL[i])
    return im
TXT = {"bandit": "A man in plain grey practice clothes, full body, three-quarter front view: his chest and face turned toward the viewer and to the left, face clearly visible, NOT seen from behind, lunging forward to the left, both hands raised high above his head gripping a long wooden staff, "
                 "chopping it down toward the left, the staff is a plain long pole with nothing on its end, feet planted on flat ground, plain white background, clean 3D render style, no text.",
       "maid": "A woman in plain grey practice clothes, full body, side view facing right, in a low blocking stance, her right arm raised above her head holding a short stick "
               "horizontally to block a blow from above, her left hand in a fist in front of her chest, feet planted on flat ground, plain white background, clean 3D render style, no text."}[ROLE]
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"p10_{ROLE}_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.9, "image": ["50", 0]}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duel10"}}}
        run("comfyui_image", g, None, {f"p10_{ROLE}_{seed}.png": b64(skel())}).convert("RGB").save(OUT / f"ref_{ROLE}_s{seed}.png"); log(ROLE, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(ROLE, seed, "failed", type(e).__name__, str(e)[:200])
skel().save(OUT / f"skel_{ROLE}.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
