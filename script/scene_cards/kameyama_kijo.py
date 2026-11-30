"""Kameyama kijo scene cards (owner doc myrealm_scene_cards_kameyama_kijo_comfyui_v0.01.md; copied from sakamoto_shuttatsu.py). Per photo (originals untouched):
1) Qwen-Image-Edit (plain edit model, card argv[3] = ai-02/0): remove modern objects, page changes per doc; 2) Anima + mymaid25d 2.5D pass + RealESRGAN x4
(pinned, alternating ai-02/2 / ai-01/3), scaled back to photo size; 3) _dk2 lower darkening (ramp 45%->85% height, x0.35 at bottom); 4) cut 9:19.5 left/center/right -> 1290x2796.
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
ANIMA_CARDS = ("ai-02/2", "ai-01/3")                   # anima only on these two, alternating (never ai-02/1, never unpinned)
COMMON = ("anime background art, 2.5D semi-realistic painted illustration, painterly brush strokes, soft cel shading, realistic lighting and depth, detailed textures, "
          "Japan 1582, Tanba mountains, late May, early summer, rainy season, no people, no text")
NEG_DOC = "autumn leaves, red maple, snow, Mount Fuji, golden pavilion, lake, sea, modern buildings, cars, electric lights, signboard, handrail, shrine torii, shimenawa"
NEG = ("photo, photograph, photorealistic, people, person, human figure, samurai, soldier, text, letters, kanji, sign, label, watermark, lowres, blurry, modern, cables, power line, pink ground, pink petals, purple tint, arch, archway, tunnel, metal roof, corrugated metal, shiny silver roof, "
       "concrete, asphalt, railing, fence, street lamp, glass window, window frame, western tower, european castle, gothic, bridge, paper streamers, stone monument, " + NEG_DOC)
CLEAN = ("Remove every modern object and person from this photo (tourists, people, signboards, information boards, benches, fences, railings, modern buildings, houses, "
         "power lines, cables, street lamps, cars). Where they were, continue the ground, trees and buildings naturally. Keep the camera angle and the layout the same.")
PAGES = {"01": ("p1_castle.jpg", (1232, 816), 0.5,
                "a Sengoku-period hilltop castle in a mountain basin, castle keep with dark wooden walls and matte dark grey clay tile roofs (kawara) on high sloped stone walls with no arches, green forested mountains around, overcast early-summer sky, afternoon light",
                " Keep the castle keep with its dark wooden walls, white plaster upper floors, grey tile roofs and its high stone base exactly where they are. "
                "The stone base is solid sloped stacked stone with no arch and no tunnel; the small entrance at its bottom stays a plain rectangular wooden doorway. The roofs are matte dark grey clay tiles, not metal. "
                "Remove the person, the sign, the bench and the fence at the lower right and the trimmed garden hedges in the foreground; replace them with natural grass and low wild shrubs. "
                "Replace the clear blue sky with an overcast early-summer sky of soft grey-white clouds and afternoon light. Behind the castle and the trees add green forested Tanba mountains in the distance. No lake, no sea."),
         "02": ("p2_mountain_path.jpg", (1152, 864), 0.5,
                "an old stone-paved mountain path through tall cedar forest, brown earth and reddish-brown fallen cedar needles on the ground, misty, quiet, daytime, a long journey over the mountains",
                " Keep the old stone-paved path through the tall cedar forest exactly as it is. Add soft mountain mist between the tree trunks in the distance. The ground beside the stones stays brown earth covered with reddish-brown fallen cedar needles. No people on the path."),
         "03": ("p3_well.jpg", (1248, 832), 0.55,
                "an old stone well inside a castle compound at night, wooden well frame with a small tile roof, wooden bucket on a rope, earthen castle wall behind, dark surroundings, faint moonlight, tense and ominous mood",
                " Turn the scene into deep night with faint pale moonlight and dark blue shadows. Keep the old well with its stone rim and its small wooden frame with the tile roof where it is. "
                "Remove the straw rope with the white paper streamers hanging on the frame, the tall stone monument, the small stone posts in front, the row of stone fence posts, the sign and the modern houses. "
                "Replace the bamboo lid with open dark water inside the stone rim that shows only a faint glint of moonlight, and hang a wooden bucket on a rope from the beam. "
                "Behind the well, instead of the houses, put a long plain earthen castle wall with a small tile roof on top and dark wooden castle buildings beyond it. The ground is packed earth. Tense and ominous mood. Nobody there.")}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"kameyama_kijo_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    i, (no, seed) = a
    if (OUT / f"kameyama_kijo_{no}_full_s{seed}_dk2.png").exists(): return
    f, SIZE, den, words, extra = PAGES[no]; den = float(os.environ.get("DEN", den))
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, CLEAN + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "kmk"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"kmk_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ANIMA_CARDS[i % 2], {f"kmk_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"kameyama_kijo_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"kameyama_kijo_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok den {den}")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = list(enumerate((p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",")))
with ThreadPoolExecutor(int(os.environ.get("WORKERS", "6"))) as ex: list(ex.map(one, JOBS))
log("DONE")
