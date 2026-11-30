"""Duel v12 w5: head-only fixes on the placed composite. Square head crop upscaled to 1024, plain Qwen-Image-Edit-2511 (ai-02/0) with the approved
sprite as picture 2, downscaled and pasted back with a feathered edge. Maid: two low twin ponytails. Bandit: blue-glowing slanted eye slits, no
human eye. Args: out_dir seed composite_rgba..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, INS = Path(sys.argv[1]), int(sys.argv[2]), [Path(p) for p in sys.argv[3:]]; OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
REFS = {"maid": flat(Image.open(R / "maid_fight_jitte_v2.png")).crop((230, 60, 560, 390)), "bandit": flat(Image.open(R / "b01_naginata_25d_0.55.png"))}
BOX = {"maid": (210, 450, 470, 710), "bandit": (740, 100, 1000, 360)}                       # head squares on the 1216x1152 layout
PROMPT = {"maid": "Picture 1 is a close-up of a young woman's head in profile looking up to the right. Change ONLY her hairstyle to TWO separate low twin ponytails like picture 2, "
                  "each tied with a small red tie: the first ponytail is tied just below her near ear and hangs down in front of her shoulder, the second ponytail is tied on the far side "
                  "and sticks out behind the back of her neck. Both ponytails clearly visible and separate. Keep her face, the white hachimaki headband, the head angle, size, position, "
                  "lighting and drawing style exactly the same. White background.",
          "bandit": "Picture 1 is a close-up of a masked man's head. Make his white mask exactly like the mask in picture 2: narrow slanted eye slits that glow blue, no human eye "
                    "visible through them, a thin straight mouth line, and the thin gold crack from the top through the right eye. Keep the head angle, size, position, hair, "
                    "headband, lighting and drawing style exactly the same. White background."}
def feather(n, r=26):
    m = Image.new("L", (n, n), 0); ImageDraw.Draw(m).rectangle([r, r, n - r, n - r], fill=255); return m.filter(ImageFilter.GaussianBlur(r / 2))
def edit(im, who, seed):
    bx = BOX[who]; n = bx[2] - bx[0]; cr = im.crop(bx).resize((1024, 1024), Image.LANCZOS)
    g = tpl("outfit_edit")
    g["21"]["inputs"]["image"] = f"hf1_{who}_{seed}.png"; g["22"]["inputs"]["image"] = f"hf2_{who}_{seed}.png"
    g["5"]["inputs"]["prompt"] = PROMPT[who]; g["6"]["inputs"]["prompt"] = ""
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1024, 1024; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12hf"
    ed = run("comfyui_edit", g, "ai-02/0", {f"hf1_{who}_{seed}.png": b64(cr), f"hf2_{who}_{seed}.png": b64(REFS[who])}).convert("RGB").resize((n, n), Image.LANCZOS)
    out = im.copy(); out.paste(ed, bx[:2], feather(n)); return out, ed
def one(a):
    k, p = a; seed = SEED + k
    try:
        im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); im = bg.convert("RGB")
        m, em = edit(im, "maid", seed); em.save(OUT / f"{p.stem}_tw{seed}.png"); log(p.name, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(p.name, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, enumerate(INS)))
log("DONE")
