"""v3: v2 + crest reference image (code-drawn 5-petal kikyo, image 2) so both tiles draw the same crest, no mountains/text, band colour matched to the original.
v2 of shuttatsu_kikyo.py (v1 crossfades ghosted the castle; crest-only paste failed because Qwen-Edit moves things by 5-12 px).
The band now starts in open sky above the castle keep and ends on the stone walls below the banners, so the whole keep is redrawn once.
Per band: 2 overlapping tiles (~1.4 MP each) -> Qwen-Edit adds the kikyo crest (plain edit, ai-02/0) -> Anima 2.5D pass den 0.3 (round-robin
ai-02/2, ai-01/3, ai-02/3) -> joined on minimum-difference seams (tile|tile vertical, band|original at top and bottom), 3 px feather, no crossfade.
Then _dk2 + 9:19.5 cuts like sakamoto_shuttatsu.py. Output tag _kikyo.  Args: out_dir seed:path:y0:y1 ...   env DEN (default 0.3)"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, ITEMS = Path(sys.argv[1]), sys.argv[2:]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"                              # plain (no-LoRA) edits: ai-02/0 only (0050tech)
DEN = float(os.environ.get("DEN", "0.3")); ANIMA = ("ai-02/2", "ai-01/3")    # anima round-robin (0050tech final rule)
CREST = Image.open("/media/cctsai/ai-data-02/cctsai/myrealm_probes/myrealm01_scratch/shu2/kikyo_ref.png").convert("RGB")
ADD = ("Add the light blue five-petal bellflower (kikyo) family crest shown in picture 2, small, near the top of EVERY white war banner (nobori) in picture 1, "
       "one crest per banner, centered on the cloth, flat and clean like a printed family emblem. Keep the banners white. "
       "Keep everything else in picture 1 exactly the same: same banners, poles, castle, walls, trees, sky, positions and colors. Do not add mountains, clouds, text, letters or writing anywhere.")
WORDS = ("mymaid25d, Japanese castle keep, tall white war banners (nobori) with a light blue bellflower (kikyo) family crest, stone walls, early summer daylight, "
         "anime background art, 2.5D semi-realistic painted illustration, painterly brush strokes, soft cel shading, no people, no text")
NEG = "photo, photograph, photorealistic, people, person, text, letters, kanji, writing, watermark, lowres, blurry, modern, crenellations, battlements, mountain, Mount Fuji, distant mountains"
OV = 240                                                                                 # tile overlap in px (seam searched inside it)
def r16(v): return max(16, round(v / 16) * 16)
def tile(im, seed):                                                                      # edit + 2.5D pass at <=1.4 MP, back to tile size
    w, h = im.size; k = min(1.0, (1.4e6 / (w * h)) ** 0.5); size = (r16(w * k), r16(h * k)); small = im.resize(size, Image.LANCZOS)
    e = edit(small, ADD, seed, size, ref=CREST).convert("RGB").resize(size, Image.LANCZOS); e.save(OUT / f"k3_edit_s{seed}.png")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = WORDS; g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = seed + 1
    g["10"]["inputs"]["filename_prefix"] = "kik"; g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"k3_{seed}.png"}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}; g["8"]["inputs"]["latent_image"] = ["21", 0]
    g["8"]["inputs"]["denoise"] = DEN; del g["7"]
    a = run("comfyui_anima", g, ANIMA[seed % 2], {f"k3_{seed}.png": b64(e)}).convert("RGB").resize((w, h), Image.LANCZOS)
    a.save(OUT / f"k3_anima_s{seed}.png"); return a
def seam(cost):                                                                          # min-cost top->bottom path, one x per row
    H, W = cost.shape; acc = cost.copy(); back = np.zeros((H, W), int)
    for y in range(1, H):
        prev = np.stack([np.r_[np.inf, acc[y - 1, :-1]], acc[y - 1], np.r_[acc[y - 1, 1:], np.inf]])
        i = prev.argmin(0); back[y] = i - 1; acc[y] += prev[i, np.arange(W)]
    xs = np.zeros(H, int); xs[-1] = acc[-1].argmin()
    for y in range(H - 1, 0, -1): xs[y - 1] = xs[y] + back[y, xs[y]]
    return xs
def soft(mask, r=3): return np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)[..., None] / 255
def dk2(full):
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y = np.arange(H) / H
    t = np.clip((y - 0.45) / 0.40, 0, 1); t = t * t * (3 - 2 * t); f = 1 - 0.65 * t
    return Image.fromarray(np.clip(a * f[:, None, None], 0, 255).astype(np.uint8))
def cut(full, seed, tag):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_shuttatsu_02_{pos}_s{seed}{tag}.png")
def one(it):
    seed, path, y0, y1 = it.split(":"); seed, y0, y1 = int(seed), int(y0), int(y1)
    try:
        full = Image.open(path).convert("RGB"); W, H = full.size; band = full.crop((0, y0, W, y1)); bw, bh = band.size; half = (bw + OV) // 2
        with ThreadPoolExecutor(2) as ex:                                                # both tiles at once (edit queue on ai-02/0)
            so = int(os.environ.get("SOFF", "0"))                                           # seed offset for a retry
            L, R = ex.map(lambda a: tile(*a), [(band.crop((0, 0, half, bh)), seed * 10 + 1 + so), (band.crop((bw - half, 0, bw, bh)), seed * 10 + 2 + so)])
        L, R, old = np.asarray(L, np.float32), np.asarray(R, np.float32), np.asarray(band, np.float32)
        ox = bw - half                                                                   # overlap = band x [ox, half)
        xs = ox + seam(np.abs(L[:, ox:] - R[:, :half - ox]).sum(-1))                     # vertical seam between the tiles
        cols = np.arange(bw)[None, :]; left = (cols < xs[:, None]).astype(np.float32)
        Lf = np.zeros_like(old); Rf = np.zeros_like(old); Lf[:, :half] = L; Rf[:, ox:] = R
        new = Lf * soft(left) + Rf * (1 - soft(left))
        mu_n, sd_n = new.reshape(-1, 3).mean(0), new.reshape(-1, 3).std(0) + 1e-3   # match band colour stats to the original band
        mu_o, sd_o = old.reshape(-1, 3).mean(0), old.reshape(-1, 3).std(0)
        new = (new - mu_n) / sd_n * sd_o + mu_o
        cost = np.abs(new - old).sum(-1); m = 160                                        # top/bottom seams into the original, searched in 160 px strips
        top = seam(cost[:m].T); bot = bh - m + seam(cost[bh - m:].T)
        rows = np.arange(bh)[:, None]; inside = ((rows >= top[None, :]) & (rows < bot[None, :])).astype(np.float32)
        mix = new * soft(inside) + old * (1 - soft(inside))
        a = np.asarray(full).copy(); a[y0:y1] = np.clip(mix, 0, 255).astype(np.uint8); full = Image.fromarray(a)
        full.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo.png"); cut(full, seed, "_kikyo")
        d = dk2(full); d.save(OUT / f"sakamoto_shuttatsu_02_full_s{seed}_kikyo_dk2.png"); cut(d, seed, "_kikyo_dk2"); log("seed", seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:150])
OUT.mkdir(parents=True, exist_ok=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(one, ITEMS))
log("DONE")
