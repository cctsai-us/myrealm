"""Duel v12w steps 2-3, crop version (whole-image 'change only one person' edits dropped or moved bodies): crop ONE fighter, plain Qwen-Image-Edit-2511
(ai-02/0) restyles that crop to the approved sprite (maid first, then bandit on the maid-fixed image), paste the crop back with a feathered edge.
Then Anima 2.5D 0.4 + RMBG, anima pinned ai-02/2 / ai-01/3 alternating. Args: out_dir seed comp_png..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, COMPS = Path(sys.argv[1]), int(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
REFS = {"maid": flat(Image.open(R / "maid_fight_jitte_v2.png")), "bandit": flat(Image.open(R / "b01_naginata_25d_0.55.png"))}   # approved sprites
BOX = {"maid": (64, 400, 624, 1152), "bandit": (592, 128, 1216, 1152)}          # crop per fighter on the 1216x1152 composition
PROMPT = {"maid": "Make the woman in picture 1 look like the woman in picture 2: the same face, brown hair in TWO low twin ponytails, white hachimaki headband, light blue-white kosode "
                  "tucked up with tasuki cord, orange sash, white shin wraps, sandals with orange straps. Keep her exact pose, position, size and shadow, keep the short iron jitte "
                  "with red grip in her raised right hand, keep anything at the edges of picture 1 unchanged, white background. Do not add weapons.",
          "bandit": "Make the man in picture 1 look like the man in picture 2: the same smooth flat white full-face mask with narrow slanted blue-glowing eye slits, a thin straight "
                    "mouth line and a thin GOLD crack from the top of the mask through the right eye, dark indigo headband knotted at the side, short messy jet-black hair, "
                    "blue-green kosode with the collar closed, white trousers with green knee patches, white shin wraps, straw sandals. Keep his exact leaping pose, position, "
                    "size and shadow, keep his naginata pole and its curved blade unchanged, keep anything at the edges of picture 1 unchanged, white background. Do not add weapons."}
def feather(w, h, full_size, box, r=28):   # soft edge only on crop sides that are inside the picture
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m); x0, y0, x1, y1 = box; W, H = full_size
    d.rectangle([0 if x0 == 0 else r, 0 if y0 == 0 else r, w if x1 >= W else w - r, h if y1 >= H else h - r], fill=255)
    return m.filter(ImageFilter.GaussianBlur(r / 2))
def edit(im, who, seed):
    bx = BOX[who]; cr = im.crop(bx); w, h = cr.size
    g = tpl("outfit_edit")
    g["21"]["inputs"]["image"] = f"wc1_{who}_{seed}.png"; g["22"]["inputs"]["image"] = f"wc2_{who}_{seed}.png"
    g["5"]["inputs"]["prompt"] = PROMPT[who]; g["6"]["inputs"]["prompt"] = ""
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = w, h
    g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12wc"
    ed = run("comfyui_edit", g, "ai-02/0", {f"wc1_{who}_{seed}.png": b64(cr), f"wc2_{who}_{seed}.png": b64(REFS[who])}).convert("RGB").resize((w, h))
    out = im.copy(); out.paste(ed, bx[:2], feather(w, h, im.size, bx)); return out
def one(a):
    k, cp = a; seed = SEED + k
    try:
        st = cp.stem
        if (OUT / f"{st}_mb{seed}_25d.png").exists(): return
        MP, BP = OUT / f"{st}_m{seed}.png", OUT / f"{st}_mb{seed}.png"
        m = Image.open(MP).convert("RGB") if MP.exists() else edit(Image.open(cp).convert("RGB"), "maid", seed); m.save(MP)
        b = Image.open(BP).convert("RGB") if BP.exists() else edit(m, "bandit", seed + 500); b.save(BP)
        a2 = tpl("new_maid")
        a2["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, two people fighting, a young woman with brown twin ponytails and white headband "
                                     "in a light blue-white kosode with orange sash blocking with a short iron jitte, a man in a white full-face mask with a gold crack and blue-green kosode "
                                     "leaping with a naginata, full body, white background")
        a2["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        a2["8"]["inputs"]["seed"] = seed + 1; a2["10"]["inputs"]["filename_prefix"] = "duel12wc25"
        a2["20"] = {"class_type": "LoadImage", "inputs": {"image": f"wc25_{seed}.png"}}; a2["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a2["8"]["inputs"]["latent_image"] = ["21", 0]; a2["8"]["inputs"]["denoise"] = 0.4; del a2["7"]
        a2["30"] = RMBG("9"); a2["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a2, ("ai-02/2", "ai-01/3")[k % 2], {f"wc25_{seed}.png": b64(b)}).save(OUT / f"{st}_mb{seed}_25d.png"); log(st, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(cp.name, seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(COMPS)))
log("DONE")
