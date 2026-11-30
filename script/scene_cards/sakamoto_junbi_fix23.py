"""sakamoto_junbi p2/p3 redo per owner IMAGE_ISSUES.md (2026-11-26). p2: no glass windows (wooden lattice / earthen wall), wooden cart hub.
p3: keep the white namako-kabe storehouses of the photo (small barred windows), no modern house / glass / sash windows / drainpipes; then set on fire at night
(fire look from Kinkaku painting, image 2). Then the same 2.5D pass + x4 upscale + 3 cuts. Args: src_dir out_dir edit_card seeds..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
SRC, OUT, CARD = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]; SEEDS = [int(s) for s in sys.argv[4:] if not s.startswith(("base=", "anima="))]; ANIMA = next((a[6:] for a in sys.argv[4:] if a.startswith("anima=")), "ai-02/2"); BASE2 = next((s[5:] for s in sys.argv[4:] if s.startswith("base=")), None); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0]); EDIT = CARD   # one edit card per process
COMMON = "anime background art, 2.5D semi-realistic painted look, realistic lighting and depth, painterly detailed textures, Japan 1582, Sakamoto Castle, late May, early summer, no people, no text"
NEG = ("photo, photograph, photorealistic, people, person, text, letters, sign, watermark, lowres, blurry, modern, cables, handrail, autumn leaves, red maple, snow, Mount Fuji, golden pavilion, "
       "modern buildings, cars, electric lights, signboard, star, logo, emblem, carpet, tree indoors, glass window, glass panes, window glass, metal hub, metal axle, iron, modern house, sash window, drainpipe, rain gutter, downpipe, two-storey house, pagoda, pavilion, golden pavilion, tower, street lamp, rain, black spots, stains on walls")
PAGES = {"02": ("p2_rice_bags.jpg", "stacks of straw rice bales piled high on an old wooden Japanese daihachi handcart, wooden wheel with a wooden hub, earthen plaster wall and wooden lattice window without glass behind, packed earth ground, preparing army provisions before a campaign, daytime", 0.45),
         "03": ("p3_kurashiki_kura.jpg", "a row of old Japanese white plaster storehouses with black and white diamond namako-kabe tile walls, small barred windows and heavy tile roofs, on fire at night, flames bursting from the roofs, embers and smoke, reflection of fire on the canal water, ominous mood", 0.42)}
SIZE = (1536, 1024)
def cut(full, no, seed):
    W, H = full.size; w = round(H * 9 / 19.5)
    for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
        full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(OUT / f"sakamoto_junbi_{no}_{pos}_s{seed}.png")
def one(seed):
    no = f"0{seed % 10}"; f, words, den = PAGES[no]
    try:
        photo = ImageOps.exif_transpose(Image.open(SRC / f)).convert("RGB"); W, H = photo.size; small = photo.resize(SIZE, Image.LANCZOS)
        done = OUT / f"p{no}_clean_s{seed}.png"
        if no == "02" and done.exists():
            clean = Image.open(done)
        elif no == "02" and BASE2:
            b = Image.open(OUT / f"p02_clean_s{BASE2}.png").convert("RGB").resize(SIZE)
            clean = edit(b, "Remove the window at the top completely: where the window is, there is only plain smooth earthen plaster wall, no window, no lattice, no opening, no light coming in. "
                         "Make the centre of the cart wheel a plain round wooden hub with a wooden peg; no metal, no bolt, no nut, no iron ring. "
                         "Keep everything else exactly the same: the rice bales, the wooden handcart, its spokes, the light and colour.", seed, SIZE)
        elif no == "02":
            clean = edit(small, "Remove every modern object (signs, labels, modern fittings). Replace the glass-paned window at the top with an old wooden lattice window with no glass at all, "
                         "and the window at the top right with plain earthen plaster wall. Make the hub at the centre of the cart wheel a plain wooden hub (no metal). "
                         "Keep everything else exactly the same: the rice bales, the wooden handcart, its spoked wheel, the wooden beams, the light and colour.", seed, SIZE)
        elif done.exists():
            clean = Image.open(done)
        else:
            dp = OUT / f"p{no}_day_s{seed}.png"
            day = Image.open(dp) if dp.exists() else edit(small, "Remove every modern object and person (power lines, street lamps, signs, cars, tourists, drainpipes, rain gutters). Replace every glass window and sash window with "
                       "small old barred wooden windows set in thick white plaster. Keep these exact white storehouses with their black and white diamond namako-kabe tile walls and heavy tile roofs. "
                       "Turn the paved street into a narrow stone-edged canal with dark water.", seed, SIZE)
            day = day.convert("RGB").resize(SIZE); day.save(OUT / f"p{no}_day_s{seed}.png")
            clean = edit(day, "Turn this exact scene into deep night and set this row of white plaster storehouses on fire: tall orange flames bursting from the tile roofs, thick dark smoke "
                         "rising into the black sky, glowing embers in the air, the fire reflected in the canal water. The white plaster walls stay clean and smooth, lit orange by the fire. "
                         "Keep these exact storehouses with their black and white diamond namako-kabe tile walls and small barred wooden windows. Remove the drainpipes. "
                         "Nothing else is added: no pagoda, no pavilion, no tower, no street lamp, no rain.", seed + 5, SIZE)
        clean = clean.convert("RGB").resize(SIZE); clean.save(OUT / f"p{no}_clean_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {words}, {COMMON}"; g["6"]["inputs"]["text"] = ("window, lattice window, shoji, bolt, nut, oversaturated, " if no == "02" else "") + NEG
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "skj"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"skj_{no}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = den; del g["7"]
        g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
        g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
        full = run("comfyui_anima", g, ANIMA, {f"skj_{no}_{seed}.png": b64(clean)}).convert("RGB").resize((W, H), Image.LANCZOS)
        full.save(OUT / f"sakamoto_junbi_{no}_full_s{seed}.png"); cut(full, no, seed); log(f"page {no} seed {seed} ok")
    except Exception as e:  # noqa: BLE001
        log(no, seed, "failed", type(e).__name__, str(e)[:150])
with ThreadPoolExecutor(6) as ex: list(ex.map(one, SEEDS))
log("DONE")
