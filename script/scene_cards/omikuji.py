"""Atago omikuji scene cards (owner doc myrealm_scene_cards_atago_omikuji_comfyui_v0.02.md, "DO IT NOW"). Per photo (4211x2800, originals untouched):
1) Qwen-Image-Edit removes modern objects (p3: also turns it to night and sets the halls on fire, fire look from image 2 = Kinkaku painting);
2) Anima + mymaid25d 2.5D pass (maid style) + RealESRGAN x4, scaled back to 4211x2800; 3) cut 9:19.5 (1292x2800) left/center/right -> 1290x2796.
Two seeds per page, all cards busy (edit ai-02/0 + ai-02/1, anima any). Args: src_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
COMMON = "2.5D semi-realistic anime background painting, realistic lighting and depth, painterly detailed textures, Japan 1582, Mount Atago summit shrine, no people, no text"
PAGES = {"01": ("p1_torii.jpg", "stone torii and stone lanterns among tall cedar trees at the mountain top shrine, late May, soft morning light", 0.45, None),
         "02": ("p2_entrance.jpg", "stone stairs leading up to wooden shrine halls, sacred quiet atmosphere, daytime", 0.45, None),
         "03": ("p3_shaden.jpg", "wooden shrine halls and corridors on fire at night, flames spreading along the roof, embers and smoke, ominous mood", 0.42, "p3_fire_reference_kinkaku.jpg")}
SIZE = (1536, 1024)                                                   # 3:2, ~1.5 MP
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_omikuji_{no}_{pos}_s{seed}.png")
def one(a):
    no, seed, egpu = a; f, words, den, ref = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        global EDIT; EDIT = egpu
        if ref:
            clean = edit(small, "Remove every modern object and person (cables, signs, plastic sheets, visitors). Turn the scene into night and set these wooden shrine halls "
                         "and corridors on fire: flames spreading along the roofs, embers and smoke, with the colour and shape of the fire and smoke like image 2. "
                         "Keep these exact shrine buildings (do not draw a golden pavilion).", seed, SIZE, Image.open(SRC / ref).convert("RGB"))
        else:
            clean = edit(small, "Remove every modern object and person from this photo (cables, signs, plastic sheets, modern visitors, handrails). Where they were, continue the "
                         "stone, wood, moss and trees naturally. Keep everything else exactly the same: every building, torii, lantern, stair, tree, light and colour.", seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(OUT / f"p{no}_clean_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"
        g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, handrail, golden pavilion"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "omk"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"omk_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, None, {f"omk_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"atago_omikuji_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [("01", 1586001, "ai-02/0"), ("02", 1586002, "ai-02/1"), ("03", 1586003, "ai-02/0"), ("01", 1586011, "ai-02/1"), ("02", 1586012, "ai-02/0"), ("03", 1586013, "ai-02/1")]
with ThreadPoolExecutor(6) as ex: list(ex.map(one, JOBS))
log("DONE")
