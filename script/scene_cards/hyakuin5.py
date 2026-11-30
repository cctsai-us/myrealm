"""Atago omikuji scene cards (owner doc myrealm_scene_cards_atago_hyakuin_comfyui_v0.02.md, "DO IT NOW"). Per photo (4211x2800, originals untouched):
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
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, Mount Atago, no people, no text"
PAGES = {"01": ("p1_kiyotaki_shrine.jpg", "two stone torii and an approach path to a small village shrine at the foot of Mount Atago, cedar trees, late May fresh green leaves, early morning mist", 0.45, (1344, 1008),
                " Change red autumn leaves and bare branches into fresh green early-summer leaves; keep the shimenawa rope."),
         "02": ("p2_tsukinowadera.jpg", "old wooden Buddhist temple hall with cypress-bark roof in a mountain forest, quiet monastery atmosphere, daytime", 0.45, (1536, 1024),
                " Replace any modern stone walls, fences and clutter in the foreground with earth or grass."),
         "03": ("p3_obaiin.jpg", "connected tatami rooms of a mountain temple at night, shoji screens dark blue with moonlight, a single candle or oil lamp, deep shadows, tense mood", 0.5, (1344, 1008),
                " Change the daytime to deep night: remove the ceiling electric lights and the sunlight on the floor, faint blue moonlight through the shoji, a single candle stand is the only light in the room.")}
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"atago_hyakuin_{no}_{pos}_s{seed}.png")
def one(a):
    no, seed, egpu = a; f, words, den, SIZE, extra = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        clean = edit(small, "Remove every modern object and person from this photo (cables, signs, explanation boards, plastic sheets, modern visitors, electric lights, handrails). Where they were, continue the "
                         "stone, wood, moss and trees naturally. Keep everything else exactly the same: every building, torii, lantern, stair, tree, light and colour." + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(OUT / f"p{no}_clean_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"
        g["6"]["inputs"]["text"] = "photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, handrail"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "hyk"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"hyk_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, "ai-02/1", {f"hyk_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"atago_hyakuin_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
ALL = [(p, 1588000 + 10 * k + int(p), "") for k in range(4) for p in ("01", "02", "03")]
JOBS = [("02", 1588042, ""), ("02", 1588052, "")]
with ThreadPoolExecutor(3) as ex: list(ex.map(one, JOBS))
log("DONE")
