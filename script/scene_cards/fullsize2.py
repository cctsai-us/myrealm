"""Owner 2026-11-26: results must keep the ORIGINAL photos' size (01a 3648x5472, 02a 5504x8256, 03 3368x6000), whole picture, no crop.
Maid style (Anima + mymaid25d @0.9, img2img 0.5) at ~1.5 MP with the photo's own aspect, then RealESRGAN x4 in the same graph, then scaled
to the exact original pixel size here. Originals never touched; new files. comfyui_anima pinned ai-02/2, ai-02/1, ai-02/2. Args: src_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
JOBS = [("01a.jpg", (1008, 1512), "misty mountain path through tall cedar and pine trees, morning fog", "ai-02/2"),
        ("02a.jpg", (1008, 1512), "old stone stairs on a mountain slope, red maple leaves, moss", "ai-02/1"),
        ("03.jpg", (928, 1648), "long stone stairs leading up to a mountain shrine", "ai-02/2")]
def one(j):
    f, size, words, gpu = j
    orig = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = orig.size
    g = tpl("new_maid"); g["4"]["inputs"]["strength_model"] = 0.9
    g["5"]["inputs"]["text"] = f"mymaid25d, scenery, no humans, {words}, Japan, detailed background"
    g["6"]["inputs"]["text"] = "lowres, worst quality, low quality, text, watermark, people, person, 1girl, photo, blurry, mount fuji"
    g["8"]["inputs"]["seed"] = 1584450; g["10"]["inputs"]["filename_prefix"] = "full"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"full_{f}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
    try:
        mid = run("comfyui_anima", g, gpu, {f"full_{f}.png": b64(orig.resize(size, Image.LANCZOS))}).convert("RGB"); mid.save(OUT / f"{Path(f).stem}_maidstyle_mid.png")
        w, h = mid.size; strips = []
        for k in range(4):                                             # 4 strips with 16 px overlap, upscaled x4 each
            y0, y1 = max(0, k * h // 4 - 16), min(h, (k + 1) * h // 4 + 16)
            gu = {"1": {"class_type": "LoadImage", "inputs": {"image": f"up_{f}_{k}.png"}},
                  "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}},
                  "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
                  "4": {"class_type": "SaveImage", "inputs": {"images": ["3", 0], "filename_prefix": "upstrip"}}}
            strips.append((y0, y1, run("comfyui_image", gu, "ai-02/3", {f"up_{f}_{k}.png": b64(mid.crop((0, y0, w, y1)))}).convert("RGB")))
        big = Image.new("RGB", (w * 4, h * 4))
        for k, (y0, y1, st) in enumerate(strips):
            top = 0 if k == 0 else 64; big.paste(st.crop((0, top, st.width, st.height)), (0, y0 * 4 + top))
        name = f"{Path(f).stem}_maidstyle_full_{W}x{H}.png"; big.resize((W, H), Image.LANCZOS).save(OUT / name); log(name, "ok", big.size)
    except Exception as e:  # noqa: BLE001
        log(f, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(3) as ex: list(ex.map(one, JOBS))
log("DONE")
