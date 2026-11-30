"""Atago omikuji scene cards (owner doc myrealm_scene_cards_atago_sanro_comfyui_v0.02.md, "DO IT NOW"). Per photo (4211x2800, originals untouched):
1) Qwen-Image-Edit removes modern objects (p3: also turns it to night and sets the halls on fire, fire look from image 2 = Kinkaku painting);
2) Anima + mymaid25d 2.5D pass (maid style) + RealESRGAN x4, scaled back to 4211x2800; 3) cut 9:19.5 (1292x2800) left/center/right -> 1290x2796.
Two seeds per page, all cards busy (edit ai-02/0 + ai-02/1, anima any). Args: src_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT, CARD, HALF = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # one edit card per process (no shared global across threads)
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, Mount Atago, late May, early summer, night, no people, no text"
NEG_DOC = "autumn leaves, red maple, snow, Mount Fuji, golden pavilion, modern objects, electric lights, signboard"      # doc section 4, all three pages
PAGES = {"01": ("p1_rengein.jpg", "wooden monastery lodging among tall cedar trees on a mountain at night, stone lantern lit, moonlight, quiet", 0.5, (1344, 1008),
                " Change it to night: dark night sky with moonlight, the stone lantern lit with a small warm flame, no daylight. Leaves are fresh early-summer green, no red autumn leaves. Replace the gravel courtyard with smooth packed earth ground, plain and even."),
         "02": ("p2_obaiin_tokonoma.jpg", "tokonoma alcove of a monk's lodging at night, hanging Buddhist scroll painting, small Buddha statue, Japanese paper andon lamp, calm and solemn", 0.42, (1344, 1008),
                " Change it to night: no daylight at all. Keep the hanging Buddhist scroll painting of a seated monk and the small Buddha statue on the alcove floor exactly where they are. The only light is a traditional Japanese paper andon lamp on a low wooden stand with a small flame; warm dim light, deep shadows."),
         "03": ("p3_kitchen.jpg", "old temple kitchen at midnight, earthen kamado stove with dying embers, firewood, lattice window with faint moonlight, ominous mood", 0.45, (1536, 1024),
                " Change it to midnight: no sunlight through the windows, only faint blue moonlight at the lattice windows. Replace the metal stove with an old earthen clay kamado stove (no metal at all) whose fire mouth glows with dying red embers as the main light. Keep the straw bales and wooden buckets as they are; no cloth, no figure, nothing shaped like a person; everything else is dark.")}
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_sanro_{no}_{pos}_s{seed}.png")
def one(a):
    no, seed, egpu = a; f, words, den, SIZE, extra = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        clean = edit(small, "Remove every modern object and person from this photo (cables, signs, explanation boards, plastic sheets, modern visitors, electric lights, handrails). Where they were, continue the "
                         "stone, wood, moss and trees naturally. Keep everything else exactly the same: every building, torii, lantern, stair, tree, light and colour." + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(OUT / f"p{no}_clean_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"
        g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, handrail, daylight, sunlight, blue sky, person, woman, ghost, hooded figure, glass lantern, kerosene lamp, metal stove, modern lamp, desk lamp, vase with face, anime girl, grid pattern, checkered texture, mesh, gravel texture, noise, " + NEG_DOC
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "snr"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"snr_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, None, {f"snr_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"atago_sanro_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
ALL = [(p, 1591500 + 10 * k + int(p), "") for k in range(4) for p in ("01",)]
JOBS = ALL
with ThreadPoolExecutor(3) as ex: list(ex.map(one, JOBS))
log("DONE")
