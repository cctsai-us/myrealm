"""Duel v12 (owner: v11 "NOT NATURAL, find how other games do it"): games pose BOTH fighters together in one sketch/3D scene, never paste two
separately-made figures. Probe: ONE Z-Image pass draws both fighters interacting (comfyui_image, no gpu_id), then the 2.5D Anima pass 0.5 + RMBG
(ai-02/2 or ai-01/3). Variants: T = text only, W = text + Warrior Poses LoRA 0.8, S = text + my two-person COCO-18 skeleton, ControlNet 0.55.
Args: out_dir variant seed..."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, VAR, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data/figures")
ML = json.load(open(DATA / "maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]   # approved maid
BL = json.load(open(DATA / "rift/bandits/bandit_01.json"))["identity_lock"]                              # approved bandit_01
W, H = 1216, 1152
MAID = f"a young adult Japanese woman, {ML['hair']}, {ML['headwear']}, {ML['outfit']}, holding a jitte: {ML['weapon']}"
BAND = f"a Japanese man, {BL['hair']}, {BL['headwear']}, wearing a {BL['mask']}, {BL['outfit']}, holding a naginata: {BL['weapon']}"
TXT = (f"Two people fighting each other in one scene, full body, side view, dynamic action, anime game key art. On the left, facing right: {MAID}, "
       "stepping in low with knees deeply bent, her right hand thrusting the jitte up to catch the descending naginata shaft just below its blade, her eyes locked on her opponent. "
       f"On the right, facing left: {BAND}, lunging forward with front knee bent and rear leg stretched far back, both hands swinging the naginata down diagonally at her. "
       "The naginata shaft and the jitte cross in the middle of the picture at the point of contact, a small spark. Both stand on the same ground facing each other, "
       "one strong diagonal line of action, sleeves and hair flowing with motion, plain white background, general audience.")
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear; ground y=1090
SK = [[(450, 410), (410, 470), (440, 480), (500, 410), (560, 335), (370, 475), (420, 550), (500, 525), (420, 690), (540, 830), (560, 1090),
       (370, 690), (300, 890), (200, 1090), (460, 398), (445, 398), None, (415, 410)],                 # maid: low step-in, jitte hand up-forward
      [(800, 300), (830, 370), (790, 385), (740, 360), (690, 330), (880, 380), (830, 400), (760, 360), (830, 640), (720, 800), (680, 1090),
       (890, 640), (1000, 850), (1110, 1090), (790, 288), (808, 288), (845, 300), None]]               # bandit: forward lunge, downward chop
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
       (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
def skel():
    im = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(im)
    for P in SK:
        for i, (a, b) in enumerate(LIMBS):
            if P[a] and P[b]: d.line([P[a], P[b]], fill=tuple(int(c * 0.6) for c in COL[i]), width=12)
        for i, p in enumerate(P):
            if p: d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=COL[i])
    return im
def one(a):
    k, seed = a
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "duel12"}}}
        imgs = {}
        if VAR == "W":   # Warrior Poses LoRA (trigger WPDaal)
            g["11"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "warrior_poses_zit.safetensors", "strength_model": 0.8}}
            g["4"]["inputs"]["model"] = ["11", 0]; g["5"]["inputs"]["text"] = "WPDaal, " + TXT
        if VAR == "S":   # two-person skeleton through Fun ControlNet Union
            g["50"] = {"class_type": "LoadImage", "inputs": {"image": f"p12_{seed}.png"}}
            g["52"] = {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}}
            g["53"] = {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.55, "image": ["50", 0]}}
            g["8"]["inputs"]["model"] = ["53", 0]; imgs = {f"p12_{seed}.png": b64(skel())}
        RP = OUT / f"{VAR}_s{seed}_raw.png"
        if (OUT / f"{VAR}_s{seed}_25d.png").exists(): return
        raw = Image.open(RP).convert("RGB") if RP.exists() else run("comfyui_image", g, "ai-02/3" if VAR == "W" else None, imgs).convert("RGB"); raw.save(OUT / f"{VAR}_s{seed}_raw.png")
        a2 = tpl("new_maid")   # mandatory 2.5D pass (approved recipe), whole duel at once so both share light and style
        a2["5"]["inputs"]["text"] = "mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, " + MAID + ", " + BAND + ", full body, white background"
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "duel12_25d"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"d12_{VAR}_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.5; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"d12_{VAR}_{seed}.png": b64(raw)}).save(OUT / f"{VAR}_s{seed}_25d.png"); log(VAR, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(VAR, seed, "failed", type(e).__name__, str(e)[:200])
skel().save(OUT / "skel_two.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(SEEDS)))
log("DONE")
