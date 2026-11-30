"""Owner 2026-11-27 "3. OK": sakamoto_shuttatsu p2 white banners get the Akechi bellflower (kikyo) crest (era.json: Akechi family crest = kikyo).
Per delivered p2 image (originals untouched): crop the banner band of the full 2500x2800 anima output into 2 overlapping tiles at native size,
1) Qwen-Edit (plain edit model, ai-02/1) adds the crest to each banner; 2) Anima + mymaid25d 2.5D pass at low denoise (ai-02/2);
3) paste the band back with feathered edges; 4) _dk2 + 9:19.5 cuts like sakamoto_shuttatsu.py. Output tag _kikyo.
Args: out_dir seed:path:y0:y1 ...   env DEN (anima denoise, default 0.3), TILES (all|left) for probes"""
import os, sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, ITEMS = Path(sys.argv[1]), sys.argv[2:]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"                              # plain (no-LoRA) edits: ai-02/0 only (0050tech 2026-11-27)
DEN = float(os.environ.get("DEN", "0.3")); TILES = os.environ.get("TILES", "all")
ADD = ("Add the same small light blue (mizuiro) Japanese bellflower (kikyo) family crest, a simple five-petal bellflower mon, near the top of EVERY white war banner (nobori), "
       "one crest per banner, centered on the cloth, flat and clean like a printed family emblem. Keep the banners white. "
       "Keep everything else exactly the same: same banners, poles, castle, walls, trees, sky, positions and colors. No text, no letters.")
WORDS = ("mymaid25d, tall white war banners (nobori) with a light blue bellflower (kikyo) family crest, Japanese castle walls, early summer daylight, "
         "anime background art, 2.5D semi-realistic painted illustration, painterly brush strokes, soft cel shading, no people, no text")
NEG = "photo, photograph, photorealistic, people, person, text, letters, kanji, watermark, lowres, blurry, modern, crenellations, battlements"
def r16(v): return max(16, round(v / 16) * 16)
def tile(im, seed):                                                                      # one tile: edit then 2.5D pass, back at tile size
    w, h = im.size; size = (r16(w), r16(h))
    e = edit(im, ADD, seed, size).convert("RGB").resize(size, Image.LANCZOS)
    e.save(OUT / f"kikyo_edit_s{seed}.png")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = WORDS; g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = seed + 1
    g["10"]["inputs"]["filename_prefix"] = "kik"; g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"kik_{seed}.png"}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}; g["8"]["inputs"]["latent_image"] = ["21", 0]
    g["8"]["inputs"]["denoise"] = DEN; del g["7"]
    a = run("comfyui_anima", g, ("ai-02/2", "ai-01/3")[seed % 2], {f"kik_{seed}.png": b64(e)}).convert("RGB").resize((w, h), Image.LANCZOS)
    a.save(OUT / f"kikyo_anima_s{seed}.png"); return a
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_shuttatsu_02_{pos}_s{seed}{tag}.png")
OUT.mkdir(parents=True, exist_ok=True)
for it in ITEMS:
    seed, path, y0, y1 = it.split(":"); seed, y0, y1 = int(seed), int(y0), int(y1)
    full = Image.open(path).convert("RGB"); W, H = full.size
    band = full.crop((0, y0, W, y1)); bw, bh = band.size; ov = 160; half = (bw + ov) // 2  # two tiles overlapping by ov px
    L = tile(band.crop((0, 0, half, bh)), seed * 10 + 1)
    if TILES == "left": log("probe left done", seed); continue
    R = tile(band.crop((bw - half, 0, bw, bh)), seed * 10 + 2)
    xs = np.arange(bw); wl = np.clip((half - xs) / ov, 0, 1)                             # left weight: 1 -> 0 across the overlap
    la = np.zeros((bh, bw, 3), np.float32); ra = np.zeros_like(la)
    la[:, :half] = np.asarray(L, np.float32); ra[:, bw - half:] = np.asarray(R, np.float32)
    new = la * wl[None, :, None] + ra * (1 - wl[None, :, None])
    ys = np.arange(bh); f = 60; wy = np.clip(np.minimum(ys, bh - 1 - ys) / f, 0, 1)      # feather the top/bottom 60 px into the old image
    old = np.asarray(band, np.float32); mix = new * wy[:, None, None] + old * (1 - wy[:, None, None])
    full.paste(Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8)), (0, y0))
    full.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo.png"); cut(full, seed, "_kikyo")
    d = dk2(full); d.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo_dk2.png"); cut(d, seed, "_kikyo_dk2"); log("seed", seed, "ok")
log("DONE")
