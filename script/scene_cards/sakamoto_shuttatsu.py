"""Sakamoto shuttatsu scene cards (owner doc myrealm_scene_cards_sakamoto_shuttatsu_comfyui_v0.01.md; copied from azuchi_kyoo.py). Per photo (originals untouched):
1) Qwen-Image-Edit (plain edit model, card argv[3] = ai-02/1): remove modern objects, page changes per doc; 2) Anima + mymaid25d 2.5D pass + RealESRGAN x4
(pinned ai-02/2), scaled back to photo size; 3) _dk2 lower darkening (ramp 45%->85% height, x0.35 at bottom); 4) cut 9:19.5 left/center/right -> 1290x2796.
Args: src_dir out_dir card pages seeds_start n   env DEN overrides denoise"""
import os, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT, CARD, PAGES_ARG, S0, N = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6]); sys.argv = ["chain", "bandit", str(OUT)]
OUT.mkdir(parents=True, exist_ok=True)
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # one edit card per process
COMMON = ("anime background art, 2.5D semi-realistic painted illustration, painterly brush strokes, soft cel shading, realistic lighting and depth, detailed textures, "
          "Japan 1582, late May, early summer, no people, no text")
NEG_DOC = "modern objects, boat, modern buildings, guardrail, electric wires, signboard, palm tree, car, autumn leaves, red maple, snow, cherry blossoms, Mount Fuji"
NEG = ("photo, photograph, photorealistic, people, person, human figure, samurai, soldier, text, letters, kanji, sign, label, watermark, lowres, blurry, modern, cables, power line, "
       "concrete, asphalt, railing, fence, street lamp, glass window, window frame, cross, crenellations, battlements, western tower, european castle, gothic, bridge, motorboat, " + NEG_DOC)
CLEAN = ("Remove every modern object and person from this photo (boats, modern buildings, guardrails, railings, fences, concrete walls, power lines, cables, signboards, people). "
         "Where they were, continue rock, water, forest and stone naturally. Keep the camera angle and the layout the same.")
PAGES = {"01": ("p1_hozu_gorge_c.jpg", (896, 1072), 0.5,
                "deep mountain gorge with steep rocky cliffs and huge boulders, a narrow old mountain footpath along the cliffside, river below, lush green forest, morning mist",
                " Remove the boat on the river. The path becomes a narrow old dirt mountain footpath with no railing that winds through the MIDDLE of the picture along the cliffside above the river, clearly visible. Add soft morning mist in the gorge. Early-summer green forest."),
         "02": ("p2_water_castle_c2.jpg", (960, 1072), 0.5,
                "Sakamoto Castle, a Japanese water castle on the shore of Lake Biwa, castle keep and turrets with white plaster walls and dark tiled roofs on tall stone walls rising from the water, many tall white war banners (nobori) along the walls of an army departing, early summer daylight, calm lake water",
                " Keep the castle keep (now in the middle of the picture, completely visible from its roof finial to its stone base, a little smaller and lower in the frame with plenty of open sky above its roof), the turrets and the stone walls rising from the water exactly where they are. Remove the modern white wall, fences and the modern buildings at the waterline; continue the plain sloped stone wall instead (no crenellations, no battlements, no parapet teeth). "
                "The water becomes a wide calm lake (Lake Biwa) reaching the horizon. Add many tall plain white war banners (nobori) without any writing on poles along the top of the stone walls, as an army prepares to depart. No people. Keep the lake surface in the lower middle empty."),
         "03": ("p3_cliff_path_c2.jpg", (1088, 1056), 0.55,
                "narrow path squeezed against a towering rock cliff above a rushing river, loosened boulders on the cliff edge ready to fall, small stones tumbling, dust in the air, tense and dangerous, overcast",
                " Remove the modern building at the top right, every railing and fence; the walkway becomes a clearly visible narrow old footpath (a flat earthen ledge about one person wide) running along the base of the towering cliff through the MIDDLE of the picture, between the cliff and the river, no railing. "
                "On the cliff top above the path add several huge loosened boulders resting on the very edge, tilting, about to fall (still touching the rock, not floating), with only a few small pebbles tumbling down and a little dust. The rushing green river stays on the left. Overcast sky, tense and dangerous mood. Keep the middle of the path empty.")}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_shuttatsu_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    no, seed = a
    if (OUT / f"sakamoto_shuttatsu_{no}_full_s{seed}_dk2.png").exists(): return
    f, SIZE, den, words, extra = PAGES[no]; den = float(os.environ.get("DEN", den))
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, CLEAN + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "shu"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"shu_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ("ai-02/2", "ai-02/3", "ai-01/3")[(seed // 10 + seed % 10) % 3], {f"shu_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"sakamoto_shuttatsu_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"sakamoto_shuttatsu_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok den {den}")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [(p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",")]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
