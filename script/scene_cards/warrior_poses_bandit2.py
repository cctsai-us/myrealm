"""Owner: "I WANT TO HAVE MORE VARIETIES OF WARRIOR POSES" + "TRY THE FIRST 3": Z-Image-Turbo + Warrior Poses LoRA (trigger WPDaal, strength 1.2, ai-02/3) draws the
maid and bandit_01 (prompt = their identity_lock) in many different combat poses, one figure per picture; then the mandatory Anima + mymaid25d 2.5D pass 0.55
(ai-02/1 or ai-02/2) and RMBG. New files. Args: out_dir"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT = Path(sys.argv[1]); sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data/figures")
ML = json.load(open(DATA / "maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
BL = json.load(open(DATA / "rift/bandits/bandit_01.json"))["identity_lock"]
DC = json.load(open("/home/cctsai/dev/myrealm/backend/data/eras/honnoji_1582/era.json"))["dress_code"]   # era dress code, read at run time
COVER = DC["rule"] + ", collar closed up to the neck, chest fully covered, the whole weapon inside the picture"
WHO = {"maid": f"a young adult Japanese woman, {ML['hair']}, {ML['headwear']}, {ML['outfit']}, wielding a jitte: {ML['weapon']}",
       "bandit": f"a Japanese man, {BL['hair']}, {BL['headwear']}, wearing a {BL['mask']}, {BL['outfit']}, wielding a naginata: {BL['weapon']}"}
POSES = ["deep forward lunge thrusting the weapon at the viewer", "leaping high in the air with the weapon raised overhead for a downward strike",
         "low crouching guard stance, weapon held ready in front", "spinning slash, body twisted, cloth flowing", "blocking a heavy blow, weapon raised horizontally above the head",
         "charging forward at full sprint, weapon held back", "sidestep dodge leaning away, one hand on the ground", "kneeling on one knee after a strike, weapon swept to the side"]
def one(a):
    i, who, pose = a; seed = 1590200 + i
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "11": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "warrior_poses_zit.safetensors", "strength_model": 0.9}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["11", 0], "shift": 3.0}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": f"WPDaal, {WHO[who]}, {COVER}, {pose}, dynamic action, full body, Japan 1582, plain white background, general audience"}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "wpose"}}}
        raw = run("comfyui_image", g, "ai-02/3", {}).convert("RGB"); raw.save(OUT / f"{who}_v2_pose{i:02d}_raw.png")
        a2 = tpl("new_maid"); a2["5"]["inputs"]["text"] = "mymaid25d, 2.5D semi-realistic, realistic lighting and shading, " + WHO[who] + f", {pose}, full body, white background"
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, katana, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair, " + DC["negative"]
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "wpose25"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"wp_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.55; del a2["7"]
        a2["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                    "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/1", "ai-02/2")[i % 2], {f"wp_{seed}.png": b64(raw)}).save(OUT / f"{who}_v2_pose{i:02d}_25d.png"); log(who, i, "ok")
    except Exception as e:  # noqa: BLE001
        log(who, i, "failed", type(e).__name__, str(e)[:200])
JOBS = [(i, "bandit", p) for i, p in enumerate(POSES)]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
