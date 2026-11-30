"""Sakamoto kijo scene cards (owner doc myrealm_scene_cards_sakamoto_kijo_comfyui_v0.01.md). Per photo (originals untouched):
1) Qwen-Image-Edit (ai-02/0) removes modern objects (p1: builds the water castle, keep shape from image 2 = Nagahama; p3: night, wooden boats);
2) Anima + mymaid25d 2.5D pass (ai-02/1) + RealESRGAN x4, scaled back to photo size; 3) cut 9:19.5 (h*9/19.5 x h) left/center/right -> 1290x2796.
Args: src_dir out_dir edit_card"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
ARGV = list(sys.argv); SRC, OUT, CARD = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # edit card for this process
import os; DIRECT = os.environ.get("KIJO_DIRECT") == "1"
ANIMA = "ai-02/2"                                                     # anima card (0050tech plan 2)
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, Lake Biwa, late May, early summer, no people, no text"
NEG = ("photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, power lines, utility pole, "
       "autumn leaves, red maple, snow, Mount Fuji, golden pavilion, modern buildings, apartment, bridge, cars, bus, playground, electric lights, signboard, "
       "motorboat, concrete pier, glass window, curtains, balcony railing, lit window, lamp, blank white sky, white background, western window, window panes, grid window, sash window, window frame, lantern light, window glow, glowing window, utility pole, power lines, rowboat, dinghy, western boat, plank skiff, white boat, chimney, barrel, mast, sail, rigging, ship mast")
E_CLEAN = ("Remove every modern object and person from this photo (power lines, utility poles, street lamps, signs, cars, buses, tourists, modern boats, "
           "concrete piers, modern glass windows, curtains, metal railings, washing machines, fences). Where they were, continue the water, stone, wood, trees and hills naturally. ")
PAGES = {
 "01": ("p1_zeze_castle_site.jpg", (1408, 1056),
        "a Sengoku-period water castle in the center of the picture, built out into Lake Biwa, tall stone walls rising straight from the lake, castle keep with white plaster walls and dark tile roofs, calm lake, green mountains in the distance, afternoon light",
        0.5, "p1_reference_nagahama_castle.jpg",
        E_CLEAN + "Delete the apartment buildings, the long bridge, the bus, the concrete pier with the fishermen and the red boat; put lake water and green wooded hills there. "
        "In the exact horizontal center of the picture, on the shore reaching into the lake, build a Sengoku-period water castle (the keep stands in the middle of the image, not at the side): tall curved stone walls rising straight out of the lake water, white plaster walls "
        "with dark tile roofs on top, and a three-storey castle keep with white walls and dark tile roofs shaped like the keep in image 2. Copy only the keep from image 2, "
        "not its trees or path. Keep the lake, the sky, the clouds and the mountains the same."),
 "02": ("p2_hikone_castle_moat.jpg", (1536, 1024),
        "castle stone walls and a white plaster turret with dark tile roofs and small windows with vertical wooden bars, reflected in a still moat, fresh green early summer leaves, soft pale blue sky with light clouds, quiet daytime, the lord returning home",
        0.5, None,
        E_CLEAN + "Keep everything else exactly the same: the stone walls, the white turret, the roofs, the trees, the reflection in the moat. Make the trees fresh early-summer green. The blank white sky becomes a soft pale-blue early-summer sky with light white clouds."),
 "03": ("p3_funaya.jpg", (1664, 944),
        "old wooden boathouses with closed wooden shutters on the water at night, all windows dark, traditional Japanese wasen boats with tall upswept pointed bows moored inside the boathouses, moonlight on the boathouse walls, clear outlines, dark water, moonlight reflection, tense and ominous mood",
        0.5, None,
        E_CLEAN + "Delete the tall utility pole behind the houses and every wire completely, fill with trees. Every boathouse ground floor is open to the water with a traditional Japanese wasen boat moored inside: dark weathered wood, long and narrow, a tall pointed upswept bow, flat bottom, a single long sculling oar (no rowboats, no dinghies, no motorboats, no furniture). Every window and every glass pane becomes "
        "closed dark wooden shutters or a wooden lattice with no glass; no window is lit. Then turn the whole scene into deep night: dark sky, dark water with a pale moonlight reflection; cool moonlight falls on the boathouse walls and roofs so every boathouse outline reads clearly; no lamps lit. "
        "Keep the same row of wooden boathouses, roofs, hill and water layout."),
}
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_kijo_{no}_{pos}_s{seed}.png")
def one(a):
    no, seed = a
    if (OUT / f"sakamoto_kijo_{no}_full_s{seed}.png").exists(): return
    f, size, words, den, ref, eprompt = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(size, Image.LANCZOS)
        cf = OUT / f"p{no}_clean_s{seed}.png"
        if cf.exists(): clean = Image.open(cf).convert("RGB")             # resume: edit already done
        elif os.environ.get("KIJO_CLEAN"): clean = Image.open(os.environ["KIJO_CLEAN"]).convert("RGB").resize(size)   # reuse a checked clean edit, new pass seed
        elif DIRECT:                                                  # no edit needed (photo has no modern objects): anima only
            clean = small; den = 0.6
            if os.environ.get("KIJO_SKY") == "1":                     # blank white sky -> pale blue gradient so the pass paints a sky
                import numpy as np
                a = np.asarray(small).astype(np.float32); m = (a.min(axis=2) > 235)[..., None]
                h = a.shape[0]; t = np.linspace(0, 1, h)[:, None, None]
                sky = (1 - t) * np.array([150, 190, 235], np.float32) + t * np.array([215, 230, 245], np.float32)
                a = np.where(m, np.broadcast_to(sky, a.shape), a); clean = Image.fromarray(a.clip(0, 255).astype(np.uint8))
        else:
            if no == "03" and os.environ.get("KIJO_TWO") == "1":       # p3 in two steps: clean by day, then night
                day = edit(small, E_CLEAN + "Delete the tall utility pole in the back and all the wires completely; put trees and roofs there. Every glass window, "
                           "aluminium frame and curtain becomes old dark wooden shutters or wooden lattice. Every boathouse ground floor is open to the water with an old "
                           "wooden Japanese boat moored inside (no motorboats, no furniture, no tarps). Keep the same row of wooden boathouses, roofs, hill and water.", seed, size)
                day.convert("RGB").resize(size).save(OUT / f"p{no}_day_s{seed}.png")
                clean = edit(day.convert("RGB").resize(size), "Turn this scene into deep night: dark navy sky, dark water, only a faint pale moonlight reflected on the water, "
                             "no lamps, no lit windows. Keep every building, boat, roof, tree and the layout exactly the same.", seed + 7, size)
            else:
                clean = edit(small, eprompt, seed, size, Image.open(SRC / ref).convert("RGB") if ref else None)
            clean = clean.convert("RGB").resize(size); clean.save(cf)
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "skk"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"skk_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[(seed // 10) % 2], {f"skk_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"sakamoto_kijo_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
BASE = int(ARGV[4]) if len(ARGV) > 4 else 1610000
PG = ARGV[5].split(",") if len(ARGV) > 5 else ["01", "02", "03"]
JOBS = [(p, BASE + 10 * k + int(p)) for k in range(4) for p in PG]
if len(ARGV) > 6: n, i = map(int, ARGV[6].split("/")); JOBS = JOBS[i::n]   # split between edit cards
with ThreadPoolExecutor(3) as ex: list(ex.map(one, JOBS))
log("DONE")
