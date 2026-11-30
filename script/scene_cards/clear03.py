"""Owner 2026-11-26 "YOUR BASE IMAGE 03 IS ALREADY VERY UNCLEAR": 03.jpg is soft/hazy (edge variance 331 vs 747 and 2219 for 01a/02a).
1) Restore a copy with RealESRGAN_x4plus (ImageUpscaleWithModel, comfyui_image pinned ai-02/3), scale back to 1290x2796 and add mild local
contrast; 2) the maid-style pass (Anima + mymaid25d at 0.9 and 1.0, img2img 0.5, comfyui_anima ai-02/2 and ai-02/1). Original files untouched.
Args: crop_png out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
CROP, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
try:
    small = Image.open(CROP).convert("RGB").resize((864, 1872), Image.LANCZOS)
    g = {"1": {"class_type": "LoadImage", "inputs": {"image": "clr03.png"}},
         "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}},
         "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
         "4": {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos", "width": 1290, "height": 2796, "crop": "disabled"}},
         "5": {"class_type": "SaveImage", "inputs": {"images": ["4", 0], "filename_prefix": "clr03"}}}
    clear = run("comfyui_image", g, "ai-02/3", {"clr03.png": b64(small)}).convert("RGB")
    clear = ImageEnhance.Contrast(clear.filter(ImageFilter.UnsharpMask(radius=3, percent=60, threshold=2))).enhance(1.1)
    clear.save(OUT / "atago_scene_03_center_clear.png"); log("atago_scene_03_center_clear.png ok")
    def pass25(a):
        i, lora = a; g = tpl("new_maid"); g["4"]["inputs"]["strength_model"] = lora
        g["5"]["inputs"]["text"] = "mymaid25d, scenery, no humans, long stone stairs leading up to a mountain shrine, Japan, detailed background"
        g["6"]["inputs"]["text"] = "lowres, worst quality, low quality, text, watermark, people, person, 1girl, photo, blurry, mount fuji"
        g["8"]["inputs"]["seed"] = 1584200 + i; g["10"]["inputs"]["filename_prefix"] = "clr25"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"clr25_{i}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
        name = f"atago_maidstyle_03clear_l{int(lora * 10)}_{i}.png"
        run("comfyui_anima", g, ("ai-02/2", "ai-02/1")[i % 2], {f"clr25_{i}.png": b64(clear.resize((864, 1872), Image.LANCZOS))}).convert("RGB").resize((1290, 2796), Image.LANCZOS).save(OUT / name); log(name, "ok")
    with ThreadPoolExecutor(4) as ex: list(ex.map(pass25, [(0, 0.9), (1, 1.0), (2, 0.9), (3, 1.0)]))
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
log("DONE")
