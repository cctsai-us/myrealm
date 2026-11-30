"""Owner 2026-11-26: "CREATE 5 MASKS" (levels in figures/rift/templates/traits.json, read at run time) + "large, mid, and small, from diff angles".
phase front: one front view per level from the approved old-mask cutout (Qwen-Edit ai-02/0) -> 2.5D pass (Anima+mymaid25d 0.45, ai-02/1|2) -> RMBG.
phase angles: each approved front -> 3 more views (left 3/4, right 3/4, side) the same way.
Sizes: every final picture cropped to the mask and saved as L 1024 / M 512 / S 256 px. New files only. Args: out_dir phase [ids...]"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, PHASE, ONLY = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]; sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
LV = {o["id"]: o for o in json.load(open("/home/cctsai/dev/myrealm/backend/data/figures/rift/templates/levels.json"))["levels"]}
BASE = Image.open("/home/cctsai/dev/myrealm/script/scene_cards/bandits/mask_cut_ref.png").convert("RGBA")
def white(im):
    bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im.convert("RGBA")); return bg.convert("RGB")
VIEWS = {"left34": "the same mask turned about 45 degrees to its left, three-quarter view, the mask's right side (with the gold crack) facing the viewer",
         "right34": "the same mask turned about 45 degrees to its right, three-quarter view",
         "side": "the same mask seen from the side, profile view, showing its thickness and curve"}
def pass25(im, lid, tag, seed, gpu):
    o = LV[lid]
    g = tpl("new_maid")
    g["5"]["inputs"]["text"] = f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, a single {o['en']}, object only, product shot, no person, white background"
    g["6"]["inputs"]["text"] = "person, girl, woman, man, skin, hair, human eyes, eyelashes, lips, anime girl, flat color, lowres, blurry, text, watermark"
    g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "m5"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"m5_{lid}_{tag}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.45; del g["7"]
    g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
               "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
    g["10"]["inputs"]["images"] = ["30", 0]
    return run("comfyui_anima", g, gpu, {f"m5_{lid}_{tag}_{seed}.png": b64(im)}).convert("RGBA")
def sizes(im, name):
    bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox(); c = im.crop(bb); m = max(c.size) * 110 // 100
    sq = Image.new("RGBA", (m, m), (0, 0, 0, 0)); sq.alpha_composite(c, ((m - c.width) // 2, (m - c.height) // 2))
    for tag, px in (("L", 1024), ("M", 512), ("S", 256)): sq.resize((px, px), Image.LANCZOS).save(OUT / f"{name}_{tag}{px}.png")
def front(a):
    i, lid = a; o = LV[lid]; seed = 1592000 + i * 10
    try:
        if lid == "blank":
            p = ("Complete the missing part of the right edge of this mask so the whole mask is visible and symmetric. Keep everything else exactly the same: "
                 "the angular white shape, the faceted cheek and nose planes, the upward-slanted narrow eye slits with faint blue glow, the thin gold crack from the forehead through the right eye, "
                 "the thin straight mouth line. Front view, plain white background, no person.")
        else:
            p = (f"Keep the exact same mask shape, size and angle as image 1 (front view), but make it a {o['en']}. "
                 "Keep the upward-slanted narrow eye slits with a faint blue glow and the thin gold crack running from the forehead down through the right eye. "
                 "Only the mask, no person, plain white background.")
        e = edit(white(BASE), p, seed, (1024, 1024)).convert("RGB"); e.save(OUT / f"{lid}_front_edit.png")
        f = pass25(e, lid, "front", seed, ("ai-02/1", "ai-02/2")[i % 2]); f.save(OUT / f"mask_{o['rank']}_{lid}_front_full.png"); sizes(f, f"mask_{o['rank']}_{lid}_front"); log(lid, "front ok")
    except Exception as e_:  # noqa: BLE001
        log(lid, "front failed", type(e_).__name__, str(e_)[:200])
def angle(a):
    i, lid, view = a; o = LV[lid]; seed = 1592500 + i
    try:
        fr = Image.open(OUT / f"mask_{o['rank']}_{lid}_front_full.png")
        e = edit(white(fr), f"Show {VIEWS[view]}. Keep the mask's design, colours, eye slits and gold crack exactly the same. Only the mask, no person, plain white background.",
                 seed, (1024, 1024)).convert("RGB"); e.save(OUT / f"{lid}_{view}_edit.png")
        f = pass25(e, lid, view, seed, ("ai-02/1", "ai-02/2")[i % 2]); f.save(OUT / f"mask_{o['rank']}_{lid}_{view}_full.png"); sizes(f, f"mask_{o['rank']}_{lid}_{view}"); log(lid, view, "ok")
    except Exception as e_:  # noqa: BLE001
        log(lid, view, "failed", type(e_).__name__, str(e_)[:200])
ids = ONLY or list(LV)
with ThreadPoolExecutor(5) as ex:
    if PHASE == "front": list(ex.map(front, [(i, lid) for i, lid in enumerate(ids)]))
    else: list(ex.map(angle, [(k, lid, v) for k, (lid, v) in enumerate([(lid, v) for lid in ids for v in VIEWS])]))
log("DONE")
