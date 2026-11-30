"""Duel v11 (owner: "a better and more exciting pose"): DYNAMIC single-person pose refs for AnyPose. My COCO-18 skeletons (lunges, twisted torso,
bent knees, flung arms) -> Z-Image-Turbo + Fun ControlNet Union (comfyui_image, no gpu_id). Plain grey practice clothes, white bg, 3D render
(AnyPose was trained on 3D poses). Args: out_dir variant seed...   variants: B1 B2 B3 (bandit, faces left) M1 M2 M3 (maid, faces right)"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, VAR, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
W, H = 832, 1216
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear ; ground y=1150
SK = {
 "B1": [(330, 330), (380, 400), (330, 410), (270, 470), (225, 520), (440, 395), (380, 470), (245, 512), (420, 640), (330, 800), (290, 1150),
        (500, 650), (610, 860), (770, 1150), (318, 318), (338, 315), None, (375, 325)],          # mid diagonal slash, both hands forward-low, deep lunge left
 "B2": [(360, 320), (400, 390), (350, 400), (385, 300), (455, 205), (460, 390), (515, 300), (475, 212), (430, 640), (330, 820), (280, 1150),
        (510, 650), (625, 870), (785, 1150), (348, 308), (368, 305), None, (405, 315)],          # wind-up: hands high over right shoulder, lunge left
 "B3": [(300, 400), (360, 460), (310, 470), (250, 540), (200, 610), (420, 455), (350, 540), (215, 600), (420, 680), (320, 840), (270, 1150),
        (500, 690), (620, 880), (790, 1150), (288, 388), (308, 385), None, (348, 395)],          # follow-through: torso leaning far forward, blade low-left
 "M1": [(450, 440), (420, 510), (470, 520), (540, 450), (600, 380), (370, 520), (300, 560), (215, 535), (460, 740), (560, 880), (605, 1150),
        (390, 740), (330, 920), (225, 1150), (462, 428), (445, 428), None, (415, 440)],          # low side-step block, jitte hand up-front, free arm flung back
 "M2": [(485, 420), (445, 480), (495, 490), (575, 495), (650, 470), (395, 490), (320, 450), (245, 415), (470, 720), (585, 860), (640, 1150),
        (400, 720), (330, 900), (200, 1150), (497, 408), (480, 408), None, (450, 420)],          # stepping in to counter, jitte arm thrust forward
 "M3": [(455, 495), (420, 560), (470, 570), (530, 480), (565, 400), (370, 570), (290, 620), (215, 600), (455, 790), (565, 920), (625, 1150),
        (385, 790), (300, 960), (200, 1150), (467, 483), (450, 483), None, (420, 495)]}         # deep crouch, jitte block above head-front
TXT = {
 "B": "A man in plain grey practice clothes, full body, three-quarter front view, face visible, turned to the left, in a deep forward lunge, front knee bent, rear leg stretched far back, "
      "torso twisted, swinging a long plain wooden staff with both hands in a powerful diagonal downward slash toward the left, dynamic action pose, motion, feet on flat ground, "
      "plain white background, clean 3D render style, no text.",
 "M": "A young woman in plain grey practice clothes, full body, three-quarter view facing right, face visible, in a low crouched fighting stance, knees deeply bent, weight low, "
      "her right hand holding a short stick horizontally in front of her to block a strike, her left arm flung out behind her for balance, dynamic action pose, motion, "
      "feet on flat ground, plain white background, clean 3D render style, no text."}
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def skel():
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im); P = SK[VAR]
    for i, (a, b) in enumerate(LIMBS):
        if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=12)
    for i, p in enumerate(P):
        if p: d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=COL[i])
    return im
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"p11_{VAR}_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.9, "image": ["50", 0]}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT[VAR[0]]}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duel11"}}}
        run("comfyui_image", g, None, {f"p11_{VAR}_{seed}.png": b64(skel())}).convert("RGB").save(OUT / f"ref_{VAR}_s{seed}.png"); log(VAR, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(VAR, seed, "failed", type(e).__name__, str(e)[:200])
skel().save(OUT / f"skel_{VAR}.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
