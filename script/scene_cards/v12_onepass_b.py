"""Duel v12b: more dramatic asymmetric clash (attacker airborne high, defender low on one knee). Based on v12 (owner: v11 "NOT NATURAL, find how other games do it"): games pose BOTH fighters together in one sketch/3D scene, never paste two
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
TXT = (f"Two people fighting each other in one scene, full body, side view, dramatic dynamic action, anime game key art, strong diagonal composition. On the right: {BAND}, "
       "LEAPING through the air toward the left, both feet off the ground, knees bent, both hands bringing the naginata down in a powerful overhead chop, his body leaning forward. "
       f"On the left: {MAID}, dropped low on one knee with her other foot planted forward, torso twisted, her right arm raised high holding the short iron jitte horizontally above her head "
       "to block the naginata shaft, her left hand pressing against the jitte to brace it, looking up at him. The pole and the jitte meet above her head, a small spark at the contact. "
       "Motion lines in the cloth, sleeves and hair flowing, ground shadow under both, plain white background, general audience.")
# COCO-18: nose neck rsho relb rwri lsho lelb lwri rhip rknee rank lhip lknee lank reye leye rear lear; ground y=1090
SK = [[(400, 560), (390, 630), (430, 640), (450, 540), (470, 430), (350, 640), (390, 560), (440, 450), (420, 830), (560, 870), (600, 1090),
       (370, 830), (320, 1000), (200, 1090), (410, 548), (396, 548), None, (375, 560)],               # maid: low kneel, jitte block above head
      [(760, 250), (800, 320), (760, 335), (680, 300), (600, 380), (850, 330), (760, 380), (650, 420), (860, 560), (800, 660), (880, 780),
       (910, 560), (980, 650), (1060, 760), (750, 238), (768, 238), (800, 250), None]]                # bandit: airborne, overhead chop down-left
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
            g["50"] = {"class_type": "LoadImage", "inputs": {"image": f"p12b_{seed}.png"}}
            g["52"] = {"class_type": "ModelPatchLoader", "inputs": {"name": "Z-Image-Turbo-Fun-Controlnet-Union.safetensors"}}
            g["53"] = {"class_type": "ZImageFunControlnet", "inputs": {"model": ["4", 0], "model_patch": ["52", 0], "vae": ["3", 0], "strength": 0.7, "image": ["50", 0]}}
            g["8"]["inputs"]["model"] = ["53", 0]; imgs = {f"p12b_{seed}.png": b64(skel())}
        RP = OUT / f"{'B' + VAR}_s{seed}_raw.png"
        if (OUT / f"{'B' + VAR}_s{seed}_25d.png").exists(): return
        raw = Image.open(RP).convert("RGB") if RP.exists() else run("comfyui_image", g, "ai-02/3" if VAR == "W" else None, imgs).convert("RGB"); raw.save(OUT / f"B{VAR}_s{seed}_raw.png")
        a2 = tpl("new_maid")   # mandatory 2.5D pass (approved recipe), whole duel at once so both share light and style
        a2["5"]["inputs"]["text"] = "mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, " + MAID + ", " + BAND + ", full body, white background"
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "duel12_25d"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"d12b_{VAR}_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.5; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"d12b_{VAR}_{seed}.png": b64(raw)}).save(OUT / f"B{VAR}_s{seed}_25d.png"); log(VAR, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(VAR, seed, "failed", type(e).__name__, str(e)[:200])
skel().save(OUT / "skel_two_b.png")
with ThreadPoolExecutor(4) as ex: list(ex.map(one, enumerate(SEEDS)))
log("DONE")
