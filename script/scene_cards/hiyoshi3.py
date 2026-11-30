"""Sakamoto Hiyoshi scene cards (owner doc myrealm_scene_cards_sakamoto_hiyoshi_comfyui_v0.01.md). Per photo (3733x2800, originals untouched):
1) Qwen-Image-Edit: remove modern objects, turn the shrine halls into 1571-burned ruins (p3: falling stones); 2) Anima + mymaid25d 2.5D pass + RealESRGAN x4,
scaled back to 3733x2800; 3) _dk2 lower darkening (ramp 45%->85% height, x0.35 at bottom); 4) cut 9:19.5 (1292x2800) left/center/right -> 1290x2796.
Edit card = argv[3] (ai-02/0), anima pinned ai-02/2. Args: src_dir out_dir card pages seeds_start n"""
import sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT, CARD, PAGES_ARG, S0, N = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6]); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # one edit card per process
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, ruins of Hiyoshi Shrine at the foot of Mount Hiei, burned eleven years ago, late May, early summer, fresh green leaves, no people, no text"
NEG_DOC = "intact shrine building, red lacquered building, vermilion fence, autumn leaves, red maple, snow, Mount Fuji, golden pavilion, modern buildings, metal handrail, signboard, car, electric lights"
NEG = ("photo, photograph, photorealistic, people, person, monk, human figure, text, letters, kanji, sign, watermark, lowres, blurry, modern, cables, power line, street lamp, "
       "glass window, drainpipe, building, hut, house, roof, temple, shrine hall, pagoda, torii, gate, guardrail, paved road, asphalt, grid pattern, checkered texture, gravel texture, " + NEG_DOC)
RUIN = (" IMPORTANT: every shrine hall in this picture burned down to the ground eleven years ago and was never rebuilt. Delete every roof, every wall, every railing and every upper floor completely; "
        "the sky and the forest are visible where the halls stood. Only the empty stone foundation platforms remain, with a few short broken charred black pillar stumps (knee to chest height) "
        "and fallen blackened roof beams lying across the foundations and the ground. No roof anywhere, no complete building, no torii gate, no small shrine, no red or vermilion lacquer, no gold ornaments. Weeds and grass grow between the stones.")
PAGES = {"01": ("p1_hiyoshi_steps.jpg", "wide old stone steps leading up to an empty stone foundation platform, charred wooden pillar stumps and fallen burnt beams where the shrine hall once stood, weeds growing between stones, quiet, overcast daylight", 0.45,
                " Remove the metal handrail on the left completely. Also remove the building at the far left edge (with its roof eave) and the white-walled building at the far right edge: both are burned too, only stone bases remain." + RUIN + " The gravel ground becomes plain flat packed earth."),
        "02": ("p2_hiyoshi_plaza.jpg", "open ground surrounded by the ruins of several burned shrine halls, only stone foundations, blackened pillar stumps and collapsed roof timbers remain, desolate and silent, daylight", 0.45,
                " Remove all three wooden buildings completely: the hall on the left, the hall in the middle at the back and the hall on the right, with all their roofs, walls, floors, railings, stairs and lanterns, and the signboard. "
                "Where each hall stood, leave only a low empty stone foundation platform with a few short broken charred black pillar stumps and blackened roof beams fallen across it. "
                "The forest and the misty mountain behind are now fully visible above the foundations. No roof, no building, no torii gate, no small shrine, no red, no gold anywhere. The gravel ground becomes plain flat packed earth with weeds; the stone path in the foreground stays."),
         "03": ("p3_hiyoshi_wall.jpg", "old dry-stone retaining wall with stone steps, stones loosened and collapsing, rocks tumbling down, dust in the air, tense and dangerous mood, dusk, open space in the middle", 0.5,
                " Remove the two black inscribed stone monuments and the big boulder with the rope completely; where they were, continue the grassy slope with a few charred wooden stumps. "
                "Many stones of the dry-stone retaining wall are loosened and the wall is collapsing: several large stones are caught mid-fall in the air in front of the wall, with dust and small stones flying; keep the stone steps and the wall layout. "
                "Keep the middle of the picture (the steps and the space just above them) open and uncluttered. Dusk light, orange-grey sky glow, darker shadows.")}
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, no, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_hiyoshi_{no}_{pos}_s{seed}{tag}.png")
def one(a):
    no, seed = a
    if (OUT / f"sakamoto_hiyoshi_{no}_full_s{seed}_dk2.png").exists(): return
    if __import__("os").environ.get("PASSONLY") and not (OUT / f"p{no}_clean_s{seed}.png").exists(): return
    f, words, den, extra = PAGES[no]; den = float(__import__("os").environ.get("DEN", den)); SIZE = (1344, 1008)
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        clean = Image.open(done) if done.exists() else edit(small, "Remove every modern object and person from this photo (cables, signs, explanation boards, inscribed stones, modern visitors, electric lights, handrails, guardrails). "
                         "Where they were, continue the stone, earth, moss and trees naturally. Keep the camera angle, the stone steps, stone walls, foundations, trees and light the same." + extra, seed, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(done)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "hys"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"hys_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[(seed // 10) % 2], {f"hys_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"sakamoto_hiyoshi_{no}_full_s{seed}.png"); cut(full, no, seed, "")
        d = dk2(full); d.save(OUT / f"sakamoto_hiyoshi_{no}_full_s{seed}_dk2.png"); cut(d, no, seed, "_dk2"); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
JOBS = [(p, S0 + 10 * k + int(p)) for k in range(N) for p in PAGES_ARG.split(",")]
with ThreadPoolExecutor(4) as ex: list(ex.map(one, JOBS))
log("DONE")
