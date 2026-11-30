"""Azuchi engun scene cards (owner doc myrealm_scene_cards_azuchi_engun_comfyui_v0.01.md; copied from azuchi_kyoo.py). Per photo (originals untouched):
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
          "Japan 1582, Azuchi Castle, late May, early summer, no people, no text")
NEG_DOC = "modern objects, signboard, handrail, electric lights, rope barrier, tourists, asphalt, Mount Fuji, snow, autumn leaves, red maple, cherry blossoms"
NEG = ("photo, photograph, photorealistic, people, person, human figure, monk, samurai, servant, text, letters, kanji, sign, label, watermark, lowres, blurry, modern, cables, "
       "power line, street lamp, stanchion, spotlight, ceiling lamp, fluorescent light, glass case, car, glass window, window frame, window pane, cross, crucifix, christian cross, envelope, wax seal, book, lectern, crenellations, battlements, wall lamp, sconce, lampshade, open book, picture frame, red seal, cabriole legs, western table, cabinet, floor lamp, latin letters, western handwriting, arched windows, sash windows, gothic, " + NEG_DOC)
CLEAN = ("Remove every modern object and person from this photo (signboards, explanation boards, handrails, rope barriers, stanchions, electric lights, spotlights, cables, modern visitors). "
         "Where they were, continue the surroundings naturally. Keep the camera angle and the layout the same.")
PAGES = {"01": ("p1_castle_tenshu.jpg", (896, 1344), 0.5,
                "tall multi-storied castle keep with white plaster walls, dark tiled roofs and gold ornaments, on a high stone base, pine trees, bright daylight, grand and imposing, low angle looking up",
                " Keep the low-angle view looking up at the castle keep. Make the keep more splendid like Azuchi Castle's tenshu: white plaster walls, dark tiled roofs with gold ornaments on the "
                "ridges and gable ends, gold roof-end tiles; gold ornaments are only traditional Japanese shachihoko and leaf crests, no crosses and no letters; all windows are small square wooden lattice windows (no arches) or dark wooden shutters, no glass and no window frames; keep the high stone base and the pine trees. Bright early-summer daylight."),
         "02": ("p2_jorakuden_hall.jpg", (1536, 1024), 0.5,
                "grand audience hall of the castle palace, gold-leaf sliding doors and painted walls, coffered ceiling, tatami floor, a single long sheet of paper with vertical brush calligraphy lying flat on a small black lacquer bundai desk in the center, tense and urgent mood, soft indoor light, open tatami space in the center",
                " Keep the hall layout, the gold-leaf painted sliding doors and walls and the coffered ceiling. Remove the visitors on the left, the explanation boards, lighting fixtures and rope barriers. "
                "Keep the tatami floor in the middle empty, except for one small low Japanese writing desk (bundai) of black lacquer with straight short legs near the center back; on it lies ONE long horizontal sheet of white paper, flat, with many thin VERTICAL columns of black brush calligraphy across its whole width. No envelopes, no folded paper, no book, no frame, no lamps, no cabinet. Leave the tatami in front of it empty. Soft indoor light."),
         "03": ("p3_cedar_road_c.jpg", (1216, 1216), 0.5,
                "old highway through a dark avenue of giant cedar trees, narrow dirt road leading into the distance, deep shadows between the trunks, tense ambush mood, late afternoon light",
                " Keep the avenue of giant cedar trees and the road leading into the distance. Remove the signboards and every modern object; the road surface becomes a narrow old dirt road that runs straight through the MIDDLE of the picture into the distance, giant cedars on both sides. "
                "Make it darker, late afternoon, with deep shadows between the trunks and a tense, dangerous ambush mood. Keep the road surface in the middle clear.")}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"azuchi_engun_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    no, seed = a
    if (OUT / f"azuchi_engun_{no}_full_s{seed}_dk2.png").exists(): return
    f, SIZE, den, words, extra = PAGES[no]; den = float(os.environ.get("DEN", den))
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, CLEAN + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "aze"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"aze_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ("ai-02/2", "ai-02/3", "ai-01/3")[(seed // 10) % 3], {f"aze_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"azuchi_engun_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"azuchi_engun_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok den {den}")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [(p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",")]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
