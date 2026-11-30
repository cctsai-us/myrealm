"""Owner 2026-11-26: results must keep the ORIGINAL photos' size (01a 3648x5472, 02a 5504x8256, 03 3368x6000), whole picture, no crop.
Maid style (Anima + mymaid25d @0.9, img2img 0.5) at ~1.5 MP with the photo's own aspect, then RealESRGAN x4 in the same graph, then scaled
to the exact original pixel size here. Originals never touched; new files. comfyui_anima pinned ai-02/2, ai-02/1, ai-02/2. Args: src_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ONLY = sys.argv[3:]; SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
DEN = {"01a.jpg": 0.46, "02a.jpg": 0.64, "03.jpg": 0.55}
JOBS = [("01a.jpg", (1008, 1512), "misty mountain path through tall cedar and pine trees, morning fog", "ai-02/2"),
        ("02a.jpg", (1008, 1512), "old stone stairs on a mountain slope, red maple leaves, moss", "ai-02/1"),
        ("03.jpg", (928, 1648), "long stone stairs leading up to a mountain shrine", "ai-02/2")]
def one(j):
    f, size, words, gpu = j
    orig = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = orig.size
    g = tpl("new_maid")   # LoRA 0.5 as in the accepted 2.5D set
    g["5"]["inputs"]["text"] = (f"mymaid25d, {words}, 2.5D semi-realistic painted background, realistic lighting and depth, detailed textures rendered as a digital painting, subtle brush strokes, game key-art quality, not a photograph, Japan 1582, Mount Atago, no people, no text, no metal handrails, no railings")
    g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, person, human, figure, text, letters, sign, watermark, logo, lowres, worst quality, blurry, modern buildings, power lines, cars, mount fuji, metal handrail, railing, stainless steel"
    g["8"]["inputs"]["seed"] = 1584600; g["10"]["inputs"]["filename_prefix"] = "full"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"full_{f}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = DEN[f]; del g["7"]
    g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
    g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}
    g["10"]["inputs"]["images"] = ["41", 0]
    try:
        big = run("comfyui_anima", g, gpu, {f"full_{f}.png": b64(orig.resize(size, Image.LANCZOS))}).convert("RGB")
        name = f"{Path(f).stem}_25d_full_{W}x{H}.png"; big.resize((W, H), Image.LANCZOS).save(OUT / name); log(name, "ok", big.size)
    except Exception as e:  # noqa: BLE001
        log(f, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(3) as ex: list(ex.map(one, [j for j in JOBS if not ONLY or j[0] in ONLY]))
log("DONE")
