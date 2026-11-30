"""Masks, owner 2026-11-26: "large, mid, and small. from diff angles", sizes drawn SEPARATELY, always 2.5D in the maid style, no shortcut.
Base = the approved front of each level. Views: front + left34 + right34 + side; each non-front view is made by Qwen-Edit (ai-02/0) from the approved front.
Then for EVERY view, three separate 2.5D renders (Anima + mymaid25d, denoise 0.55, ai-02/1|2), each at its own working size and detail level:
L = 1024 render, full detail; M = 768 render, cleaner shapes; S = 512 render, simple bold shapes readable as a small icon. RMBG each, then exact
target sizes L1024 / M512 / S256. Blank/black/crimson use the no-facial-features prompt that fixed the face problem. New files. Args: out_dir"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
M5, LEVELS = Path(sys.argv[1]), sys.argv[2:]; OUT = M5 / "views"; sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
LV = {o["id"]: o for o in json.load(open("/home/cctsai/dev/myrealm/backend/data/figures/rift/templates/levels.json"))["levels"]}
FRONT = {"blank": "master/master_white_25d_v4_d55_s1595042.png", "black": "gray_front_approved.png", "crimson": "v3nf55_crimson_v3front_full.png",
         "fox": "p65_fox_front_full.png", "oni": "p65_oni_front_full.png"}               # approved fronts
FLAT = {"blank", "black", "crimson"}                                                        # need the no-facial-features prompt
VIEWS = {"left34": "the same mask turned about 45 degrees to its left, three-quarter view",
         "right34": "the same mask turned about 45 degrees to its right, three-quarter view",
         "side": "the same mask seen from the side, profile view, showing its thickness and curve"}
SIZES = {"L": (1024, 1024, "highly detailed"), "M": (768, 512, "clean shapes, moderate detail"),
         "S": (512, 256, "simple bold shapes, minimal detail, clearly readable as a small game icon, bold thick gold crack line")}
def white(im):
    bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im.convert("RGBA")); return bg.convert("RGB")
def render(src_rgb, lid, view, size, i):
    o = LV[lid]; work, target, detail = SIZES[size]
    if (OUT / f"mask_{o['rank']}_{lid}_{view}_{size}{target}.png").exists(): return
    g = tpl("new_maid")
    extra = ", smooth featureless mask surface with flat angular facets, no nose shape, no lips, only a thin straight line for the mouth" if lid in FLAT else ""
    g["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, a single {o['en']}{extra}, {detail}, object only, product shot, no person, white background"
    neg = "person, girl, woman, man, skin, hair, human eyes, eyelashes, anime girl, flat color, lowres, blurry, text, watermark, broken edge"
    if lid in FLAT: neg += ", lips, mouth, nose, nostrils, human face, realistic face, sculpted face, chin"
    g["6"]["inputs"]["text"] = neg
    g["8"]["inputs"]["seed"] = 1594000 + i; g["10"]["inputs"]["filename_prefix"] = "mv"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"mv_{lid}_{view}_{size}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
    g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
               "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
    g["10"]["inputs"]["images"] = ["30", 0]
    out = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[i % 2], {f"mv_{lid}_{view}_{size}.png": b64(src_rgb.resize((work, work), Image.LANCZOS))}).convert("RGBA")
    bb = out.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox(); c = out.crop(bb); m = max(c.size) * 110 // 100
    sq = Image.new("RGBA", (m, m), (0, 0, 0, 0)); sq.alpha_composite(c, ((m - c.width) // 2, (m - c.height) // 2))
    sq.resize((target, target), Image.LANCZOS).save(OUT / f"mask_{o['rank']}_{lid}_{view}_{size}{target}.png")
def job(a):
    i, lid, view = a
    try:
        if view == "front": base = white(Image.open(M5 / FRONT[lid]))
        elif all((OUT / f"mask_{LV[lid]['rank']}_{lid}_{view}_{z}{SIZES[z][1]}.png").exists() for z in SIZES): log(lid, view, "ok (kept)"); return
        elif view == "right34":
            src_m = white(Image.open(M5 / FRONT[lid])).transpose(Image.FLIP_LEFT_RIGHT)
            base = edit(src_m, f"Show {VIEWS['left34']}. Keep the mask's design, colours, eye slits and gold crack exactly the same. "
                        "Only the mask, no person, plain white background.", 1594500 + i, (1024, 1024)).convert("RGB").transpose(Image.FLIP_LEFT_RIGHT)
            base.save(OUT / f"{lid}_{view}_edit.png")
        else:
            base = edit(white(Image.open(M5 / FRONT[lid])), f"Show {VIEWS[view]}. Keep the mask's design, colours, eye slits and gold crack exactly the same. "
                        "Only the mask, no person, plain white background.", 1594500 + i, (1024, 1024)).convert("RGB")
            base.save(OUT / f"{lid}_{view}_edit.png")
        for k, size in enumerate(SIZES): render(base, lid, view, size, i * 3 + k)
        log(lid, view, "ok")
    except Exception as e:  # noqa: BLE001
        log(lid, view, "failed", type(e).__name__, str(e)[:200])
JOBS = [(i, lid, v) for i, (lid, v) in enumerate([(lid, v) for lid in (LEVELS or FRONT) for v in ("front", "left34", "right34", "side")])]
with ThreadPoolExecutor(4) as ex: list(ex.map(job, JOBS))
log("DONE")
