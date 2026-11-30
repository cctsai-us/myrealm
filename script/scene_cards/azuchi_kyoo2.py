"""v2 (review r1: p1 steps turned to modern concrete + keep painted white; p2 edit pushed the trays to the edges so the center crop was empty tatami; p3 a window showed blue daylight). Azuchi kyoo scene cards (owner doc myrealm_scene_cards_azuchi_kyoo_comfyui_v0.01.md). Per photo (originals untouched):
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
NEG_DOC = "modern objects, signboard, handrail, electric lights, glass, plastic, chopstick wrapper, paper placemat, beer glass, Mount Fuji, snow, autumn leaves, red maple, cherry blossoms"
NEG = ("photo, photograph, photorealistic, people, person, human figure, monk, samurai, servant, text, letters, kanji, sign, label, watermark, lowres, blurry, modern, cables, "
       "spoon, fork, knife, western cutlery, concrete, concrete stairs, curb, white castle, Himeji castle, daylight window, blue sky through window, power line, street lamp, rope barrier, stanchion, spotlight, ceiling lamp, fluorescent light, glass case, " + NEG_DOC)
CLEAN = ("Remove every modern object and person from this photo (signboards, explanation boards, handrails, rope barriers, stanchions, electric lights, spotlights, cables, modern visitors). "
         "Where they were, continue the surroundings naturally. Keep the camera angle and the layout the same.")
PAGES = {"01": ("p1_otemichi.jpg", (1008, 1344), 0.5,
                "wide straight stairway of rough uneven old natural stones climbing up the castle hill, irregular weathered stone steps, dry-stone walls on both sides, fresh green trees, the tall multi-storied tenshu of Azuchi Castle at the top with black-lacquered walls, a red octagonal upper floor and a gold top floor with gold roof tiles, bright morning daylight",
                " Keep the stone steps exactly as old rough irregular natural stones as in the photo (no concrete, no smooth blocks, no curbs). Remove the signboards, the handrail and any modern items. At the top of the stone stairway, far up the hill and above the trees, add the tall "
                "five-storied tenshu keep of Azuchi Castle (black-lacquered walls, dark tiled roofs with gold ornaments, a red octagonal upper floor and a gold square top floor), small in the distance and centered horizontally, no other building next to it, "
                "not covering the stairway. Bright early-summer morning light, fresh green leaves."),
         "02": ("p2_zen_trays.jpg", (1344, 1008), 0.45,
                "formal honzen feast on tatami, several red lacquered legged trays (zen) lined up, grilled sea bream, funazushi, abalone, pike conger, rice and soup in lacquered bowls, luxurious and festive, soft indoor light",
                " Keep both red-lacquered legged trays exactly where they are in the photo, side by side and close together, same size and same position. Replace all the dishes with a formal 1582 honzen feast: a whole grilled sea bream, slices of funazushi, abalone, "
                "grilled pike conger, a lacquered bowl of white rice and a lacquered soup bowl with lid, in red and black lacquered dishes. Remove the chopstick wrappers, paper placemats, "
                "and any modern glass or plastic."),
         "03": ("p3_shoin_hall.jpg", (1536, 1024), 0.5,
                "grand reception hall of the castle palace, gold-leaf sliding doors painted with pine trees, coffered ceiling, rows of red lacquered feast trays laid out on the tatami, tense and ominous mood, dim candlelight at night, dark high windows, empty floor in the center",
                " Keep the room layout, the gold-leaf sliding doors with painted pine trees and the coffered ceiling. Remove the explanation boards, rope barriers, stanchions and all electric lights. "
                "Lay rows of small red-lacquered legged feast trays on the tatami along the left and right sides; keep the tatami floor in the center empty. "
                "Make the room dim, lit only by a few tall candle stands (shokudai), with deep shadows and a tense, ominous mood. It is night: the high paper windows are dark, no daylight and no blue sky anywhere.")}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"azuchi_kyoo_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    no, seed = a
    if (OUT / f"azuchi_kyoo_{no}_full_s{seed}_dk2.png").exists(): return
    f, SIZE, den, words, extra = PAGES[no]; den = float(os.environ.get("DEN", den))
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, CLEAN + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "azk"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"azk_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, "ai-02/2", {f"azk_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"azuchi_kyoo_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"azuchi_kyoo_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok den {den}")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [(p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",")]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
