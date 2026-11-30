"""Duel v12_04: front-facing 3/4 pose reference for the thief (AnyPose image 2): Z-Image-Turbo raw, optional Warrior Poses LoRA (trigger WPDaal),
plain grey clothes, white background, leaping down-slash to the lower left with chest and face toward the viewer. comfyui_image pinned ai-02/3.
Args: out_dir lora(0/1) seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, LORA, SEEDS = Path(sys.argv[1]), sys.argv[2] == "1", [int(s) for s in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
TXT = ("A man in plain grey practice clothes, full body, LEAPING through the air toward the left, both feet off the ground, knees bent, his body turned three-quarters "
       "TOWARD THE VIEWER so his chest and face face the viewer, both arms stretched far out to the LEFT, both hands gripping a long plain wooden pole that points to the left and "
       "slightly downward, nearly horizontal, the far end of the pole far out on the left at shoulder height, striking down at someone on the left, his body on the right half of the picture, "
       "dynamic action pose, plain white background, clean 3D render style, no text.")
def one(seed):
    try:
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
             "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
             "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
             "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": ("WPDaal, " if LORA else "") + TXT}},
             "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
             "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
             "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
                   "steps": 9, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
             "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
             "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "bref12"}}}
        if LORA:
            g["11"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "warrior_poses_zit.safetensors", "strength_model": 1.0}}; g["4"]["inputs"]["model"] = ["11", 0]
        run("comfyui_image", g, "ai-02/3", {}).convert("RGB").save(OUT / f"bref2_{'w' if LORA else 'z'}_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
