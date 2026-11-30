"""Real clash duel (owner: "THE FIGHTING IS NOT REAL TWO OF THEM FIGHTING"): a drawn two-fighter OpenPose skeleton drives Z-Image-Turbo through
Z-Image-Turbo-Fun-Controlnet-Union (ai-02/3), prompt = identity_lock of maid 01a211aa + bandit_01; then Anima + mymaid25d 2.5D pass 0.55 (ai-02/2)
and RMBG for a transparent background. New files only. Args: out_dir seed..."""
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
# COCO-18 keypoints: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear
MAID = [(530, 270), (500, 330), (470, 340), (560, 250), (650, 200), (530, 335), (590, 400), (640, 380), (460, 560), (380, 700), (300, 880),
        (510, 560), (600, 680), (610, 880), (540, 262), (525, 258), (505, 265), None]                      # lunging right, jitte raised to block
BAND = [(990, 260), (1020, 320), (1050, 330), (980, 230), (900, 180), (990, 330), (930, 300), (840, 260), (1060, 560), (1150, 700), (1230, 890),
        (1010, 560), (930, 690), (900, 890), (980, 250), (995, 248), None, (1015, 255)]                    # leaning left, naginata swung down at her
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
TXT = (f"Two people fighting each other in a dynamic close-combat action scene, full body, side view, weapons clashing. "
       f"On the left a young adult Japanese woman, {M['hair']}, {M['headwear']}, {M['outfit']}, lunging forward and blocking with a jitte held up in her right hand: {M['weapon']}. "
       f"On the right a male bandit, {B['hair']}, {B['headwear']}, wearing a {B['mask']}, {B['outfit']}, swinging a naginata down at her with both hands: {B['weapon']}. "
       "The naginata shaft strikes against her jitte. Japan 1582, plain white background, 2.5D semi-realistic anime game art, detailed, general audience.")
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "50": {"class_type": "LoadImage", "inputs": {"image": f"pose_{seed}.png"}},
             "52": {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}},
             "53": {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.9, "image": ["50", 0]}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["53", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duelpose"}}}
        raw = run("comfyui_image", g, "ai-02/3", {f"pose_{seed}.png": b64(pose_img())}).convert("RGB"); raw.save(OUT / f"duel_pose_step1_s{seed}.png"); log(seed, "step1 ok")
        a = tpl("new_maid")
        a["5"]["inputs"]["text"] = ("mymaid25d, two people fighting, a young woman with brown low twin ponytails and white headband blocking with a short iron jitte, "
                                    "a masked male bandit swinging a naginata, dynamic action, full body, white background")
        a["6"]["inputs"]["text"] = "photo, lowres, blurry, extra limbs, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair"
        a["8"]["inputs"]["seed"] = seed + 1; a["10"]["inputs"]["filename_prefix"] = "duelpose25"
        a["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dp25_{seed}.png"}}; a["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a["8"]["inputs"]["latent_image"] = ["21", 0]; a["8"]["inputs"]["denoise"] = 0.55; del a["7"]
        a["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        a["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a, "ai-02/2", {f"dp25_{seed}.png": b64(raw)}).save(OUT / f"duel_pose_25d_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
pose_img().save(OUT / "duel_pose_skeleton.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
