"""Duel v3 (owner rule: ALWAYS 2.5D): each re-posed fighter gets the Anima + mymaid25d 2.5D pass at 0.55 with SetLatentNoiseMask so the head/mask and the
weapon are NOT repainted (protected zones from the posed image, 1024 px coords), and those zones are pasted back feathered; RMBG alpha (ai-02/3);
then the two are placed so the bandit's naginata pole crosses the maid's raised jitte. New files. Args: out_dir"""
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT = Path(sys.argv[1]); sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0])
def keep_mask(boxes, lines):
    m = Image.new("L", (1024, 1024), 0); d = ImageDraw.Draw(m)
    for b in boxes: d.rectangle(b, fill=255)
    for a, b, w in lines: d.line([a, b], fill=255, width=w)
    return m
FIGHTERS = {
  "maid": ("maid_posed_s1589202.png", "ai-02/2", keep_mask([(400, 180, 610, 360), (260, 0, 780, 70), (270, 100, 470, 200)], [((290, 160), (760, 20), 70)]),
           "mymaid25d, 1girl, solo, young adult woman, brown hair in low twin ponytails, white hachimaki headband, white kosode, orange sash, raising a jitte overhead to block, fighting stance, full body, white background"),
  "bandit": ("bandit_chop_s1589301.png", "ai-02/1", keep_mask([(400, 180, 540, 340), (520, 180, 680, 280), (150, 70, 420, 180)], [((166, 110), (900, 360), 60)]),
             "mymaid25d, 1boy, solo, man in a white full-face mask, short messy black hair, dark indigo headband, blue kosode, white trousers with green knee patches, chopping down with a naginata, fighting stance, full body, white background")}
def one(who):
    f, gpu, keep, words = FIGHTERS[who]; im = Image.open(OUT / f).convert("RGB").resize((1024, 1024)); keep.save(OUT / f"{who}_keepmask.png")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = words
    g["6"]["inputs"]["text"] = "photo, lowres, blurry, flat colors, extra limbs, extra weapons, katana, bare skin, revealing clothes, text, watermark, blonde hair"
    g["8"]["inputs"]["seed"] = 1589401; g["10"]["inputs"]["filename_prefix"] = "dprot"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dprot_{who}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"dprotm_{who}.png", "channel": "red"}}
    g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
    g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
    paint = Image.eval(keep, lambda v: 255 - v).convert("RGB")                          # white = repaint (2.5D), black = keep
    out = run("comfyui_anima", g, gpu, {f"dprot_{who}.png": b64(im), f"dprotm_{who}.png": b64(paint)}).convert("RGB").resize((1024, 1024))
    out.paste(im, (0, 0), keep.filter(ImageFilter.GaussianBlur(6))); out.save(OUT / f"{who}_25d_protected.png")
    c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"dprotc_{who}.png"}},
         "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
         "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "dprotc"}}}
    run("comfyui_image", c, "ai-02/3", {f"dprotc_{who}.png": b64(out)}).convert("RGBA").save(OUT / f"{who}_25d_cut.png"); log(who, "ok")
with ThreadPoolExecutor(2) as ex: list(ex.map(one, ["maid", "bandit"]))
m = Image.open(OUT / "maid_25d_cut.png"); b = Image.open(OUT / "bandit_25d_cut.png")
for name, off in (("a", (140, -180)), ("b", (200, -160)), ("c", (260, -140))):
    W = 1024 + off[0] + 60; H = 1024 - off[1] + 40; cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cv.alpha_composite(m, (20, -off[1] + 20)); cv.alpha_composite(b, (20 + off[0], 20))
    cv = cv.crop(cv.getchannel("A").getbbox()); cv.save(OUT / f"duel_v3_{name}.png"); log("composite", name, cv.size)
log("DONE")
