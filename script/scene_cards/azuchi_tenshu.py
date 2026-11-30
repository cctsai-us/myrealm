"""Azuchi tenshu (E5, keep burning) scene cards (owner doc myrealm_scene_cards_azuchi_tenshu_comfyui_v0.01.md); template azuchi_kyoo.py. Per photo (originals untouched):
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
COMMON = ("anime background art, 2.5D semi-realistic painted illustration, painterly brush strokes, soft cel shading, dramatic firelight and depth, detailed textures, "
          "Japan 1582, Azuchi Castle, mid-summer night, great fire, no people, no text")
NEG_DOC = "modern objects, signboard, electric lights, fire extinguisher, tourists, swans, red bridge, snow, cherry blossoms, autumn leaves, Mount Fuji, daylight blue sky"
NEG = ("photo, photograph, photorealistic, people, person, human figure, silhouette of a person, samurai, text, letters, kanji, sign, label, watermark, lowres, blurry, modern, cables, "
       "power line, street lamp, glass window, Western window, cross, battlement, crenellation, white castle, white plaster walls, Himeji castle, daylight, blue sky, sunset sky, "
       "fluorescent light, spotlight, arched windows, round windows, diamond lattice, leaded glass window, white wall, crenellated wall, castle tower with battlements, half-timbered house, balcony, Gothic, European building, Chinese pagoda, " + NEG_DOC)
AZ = ("Make the castle keep look like Azuchi Castle's tenshu: black-lacquered walls, an octagonal red-lacquered upper floor, gold-tiled roof ridges with gold ornaments, "
      "no white plaster walls; only small rectangular wooden lattice windows (no arched or round windows). ")
NIGHT_FIRE = (" Change it to a dark mid-summer night (no daylight, no blue sky); the only light is the fire.")
CLEAN = ("Remove every modern object and person from this photo (signboards, explanation boards, handrails, red railings, swans, electric lights, spotlights, fire extinguishers, cables, tourists). "
         "Where they were, continue the surroundings naturally. Keep the camera angle and the layout the same.")
PAGES = {"01": ("p1_castle_keep.jpg", (1344, 896), 0.5,
                "tall Japanese castle keep with gold roof ridges and black walls on a high stone base, rectangular lattice windows, thick black smoke and flames pouring from the upper floors, orange glow reflected in the moat, night sky lit red, ominous",
                " " + AZ + "Keep the keep, the stone base and the moat where they are, and keep empty night sky above the roof top. Thick black smoke and bright orange flames pour out of the upper floors of the keep; "
                "the moat water reflects the orange firelight; the night sky above is lit dull red by the fire." + NIGHT_FIRE),
         "02": ("p2_castle_sunset.jpg", (1344, 896), 0.5,
                "grand gilded castle keep complex completely engulfed in roaring flames, burning roofs collapsing, sparks and embers swirling into the night sky, tragic and spectacular",
                " " + AZ + "Keep the layout of the keep complex and its stone walls. Repaint every white plaster wall and white tower at the bottom as dark wooden walls with black-tiled roofs (no white walls, no crenellations). The whole keep complex is engulfed in roaring orange flames, burning roofs collapsing, "
                "sparks and embers swirling up into the night sky, thick smoke; the sunset is gone, all orange light comes from the fire." + NIGHT_FIRE),
         "03": ("p3_keep_interior.jpg", (1120, 896), 0.5,
                "interior of a castle keep on fire, wooden pillars and beams burning, flames and smoke pouring in through the lattice windows, gold folding screens and lacquered treasure boxes scattered on the floor, intense orange light and deep shadows, empty floor in the center",
                " Keep the room layout, the wooden pillars, beams and the windows; the windows have a plain square wooden grid lattice (no diamond pattern, no glass). Remove the sign stand, the fire extinguisher and any modern items. "
                "The pillars and ceiling beams at the sides are on fire; flames and smoke pour in through the lattice windows; a few gold folding screens and black-and-gold lacquered "
                "treasure boxes lie scattered near the left and right walls; keep the wooden floor in the center of the picture empty. Intense orange firelight and deep shadows." + NIGHT_FIRE)}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"azuchi_tenshu_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    no, seed = a
    if (OUT / f"azuchi_tenshu_{no}_full_s{seed}_dk2.png").exists(): return
    f, SIZE, den, words, extra = PAGES[no]; den = float(os.environ.get("DEN", den))
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, CLEAN + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "azt"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"azt_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, os.environ.get("CARD_ANIMA") or ("ai-02/2", "ai-02/3", "ai-01/3")[(seed // 10) % 3], {f"azt_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"azuchi_tenshu_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"azuchi_tenshu_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok den {den}")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
ONLY = set(int(x) for x in os.environ.get("ONLY","").split(",") if x)
JOBS = [(p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",") if not ONLY or S0 + 10 * k + int(p) in ONLY]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
