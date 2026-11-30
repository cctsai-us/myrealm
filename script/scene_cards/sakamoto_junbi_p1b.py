"""Atago omikuji scene cards (owner doc myrealm_scene_cards_sakamoto_junbi_comfyui_v0.02.md, "DO IT NOW"). Per photo (4211x2800, originals untouched):
1) Qwen-Image-Edit removes modern objects (p3: also turns it to night and sets the halls on fire, fire look from image 2 = Kinkaku painting);
2) Anima + mymaid25d 2.5D pass (maid style) + RealESRGAN x4, scaled back to 4211x2800; 3) cut 9:19.5 (1292x2800) left/center/right -> 1290x2796.
Two seeds per page, all cards busy (edit ai-02/0 + ai-02/1, anima any). Args: src_dir out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT, CARD = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # one edit card per process
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, Sakamoto Castle, late May, early summer, no people, no text"
PAGES = {"01": ("p1_kura.jpg", "white plaster storehouse walls with dark tile roofs inside a Sengoku-period castle, flat smooth packed earth courtyard, small wooden lattice windows, quiet daytime, soft light", 0.55, None),
         "02": ("p2_rice_bags.jpg", "stacks of straw rice bales piled high on an old wooden Japanese handcart with solid wooden wheels, packed earth ground in front of a storehouse, preparing army provisions before a campaign, daytime", 0.45, None),
         "03": ("p3_kurashiki_kura.jpg", "a row of white plaster storehouses on fire at night, flames bursting from the roofs and windows, embers and smoke, reflection of fire on the water, ominous mood", 0.5, "p3_fire_reference_kinkaku.jpg")}
SIZE = (1536, 1024)                                                   # 3:2, ~1.5 MP
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_junbi_{no}_{pos}_s{seed}.png")
def one(a):
    no, seed, egpu = a; f, words, den, ref = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        if ref:
            clean = edit(small, "Remove every modern object and person (power lines, street lamps, signs, modern window frames, cars, tourists). Turn the scene into deep night and set "
                         "this row of white plaster storehouses on fire: flames bursting from the roofs and windows, embers and smoke, the fire reflected on the canal water, "
                         "with the colour and shape of the fire and smoke like image 2. Keep these exact storehouses (do not draw a golden pavilion).", seed, SIZE, Image.open(SRC / ref).convert("RGB"))
        else:
            clean = edit(small, "Remove every modern object and person from this photo (power lines, street lamps, signs, signboards, modern window frames, cars, tourists, handrails). Where they were, continue the "
                         "stone, wood, moss and trees naturally. Keep everything else exactly the same: every building, wall, roof, rice bale, cart, tree, light and colour. The asphalt road becomes a flat, even, smooth packed-earth courtyard (no piles, no mounds, no rocks); modern glass windows become small wooden lattice windows.", seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(OUT / f"p{no}_clean_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"
        g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, handrail, autumn leaves, red maple, snow, Mount Fuji, golden pavilion, modern buildings, cars, electric lights, signboard, sign, star, logo, emblem, carpet, tree indoors, asphalt, glass window, window frame, photo, dirt mounds, piles of soil, satellite dish, construction site"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "skj"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"skj_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, None, {f"skj_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"sakamoto_junbi_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [(p, 1600300 + 10 * k + int(p), "ai-02/0") for k in range(4) for p in ("01",)]
JOBS = [j for j in JOBS if j[2] == CARD]
with ThreadPoolExecutor(3) as ex: list(ex.map(one, JOBS))
log("DONE")
