"""Renga page 3 at dusk (doc: dusk, slightly ominous). Input = the already rail-free photo; Qwen-Edit (ai-02/0) only changes the time of day to dusk;
Anima + mymaid25d 2.5D pass 0.42 + RealESRGAN x4 (ai-02/2) -> 3368x6000 -> 9:19.5 cuts. New files. Args: clean_png out_dir seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
CL, OUT, SEEDS = sys.argv[1], Path(sys.argv[2]), [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
clean = Image.open(CL).convert("RGB").resize((928, 1648), Image.LANCZOS)
def one(seed):
    try:
        dusk = edit(clean, "Change the time of day to dusk: orange and purple evening sky, low warm light, long shadows, a slightly ominous mood. "
                    "Keep everything else exactly the same: the shrine building at the top, every stair, lantern, tree and the layout. No handrails, no people.", seed, (928, 1648)).convert("RGB")
        dusk.save(OUT / f"p03_dusk_s{seed}.png")
        g = tpl("new_maid")
        g["5"]["inputs"]["text"] = ("mymaid25d, anime background art, 2.5D semi-realistic painted look, long stone stairs leading up to a mountain shrine building at the top, "
                                    "dusk, orange and purple sky, slightly ominous mood, stone lanterns, cedar trees, Japan 1582, Mount Atago, no people, no text")
        g["6"]["inputs"]["text"] = "photo, photorealistic, people, text, watermark, lowres, blurry, handrail, railing, metal, modern, daytime, blue sky"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "dusk03"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dusk03_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.42; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, "ai-02/2", {f"dusk03_{seed}.png": b64(dusk)}).convert("RGB").resize((3368, 6000), Image.LANCZOS)
        full.save(OUT / f"atago_scene_03_full_s{seed}.png"); w = round(6000 * 9 / 19.5)
        for pos, x0 in (("left", 0), ("center", (3368 - w) // 2), ("right", 3368 - w)):
            full.crop((x0, 0, x0 + w, 6000)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_scene_03_{pos}_s{seed}.png")
        log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
