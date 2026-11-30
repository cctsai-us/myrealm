"""Sanro page 3 (owner OK 2026-11-26): replace ONLY the stove region with an earthen kamado (reference = public-domain Kamado-M1685 photo, cropped to the stove). Based on the maid weapon fix:
replace ONLY the maid's weapon with a real jitte: crop around the weapon box, upscale to 1024, Qwen-Edit with SetLatentNoiseMask on the weapon area
and the real jitte photo as image 2 (ai-02/0); then Anima + mymaid25d 2.5D pass 0.5 masked to the same area (ai-02/2); paste back feathered; RMBG (ai-02/3).
Args: dir stem box(x0,y0,x1,y1) seed"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM, BOX, SEED = Path(sys.argv[1]), sys.argv[2], tuple(int(v) for v in sys.argv[3].split(",")), int(sys.argv[4]); sys.argv = ["chain", "bandit", str(P)]
exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
img = Image.open(P / f"{STEM}.png").convert("RGB"); JREF = Image.open("/media/cctsai/ai-data-02/cctsai/myrealm_probes/myrealm01_scratch/kamado_ref/kamado_ref_crop.png").convert("RGB")
cx, cy = (BOX[0] + BOX[2]) // 2, (BOX[1] + BOX[3]) // 2; S = max(BOX[2] - BOX[0], BOX[3] - BOX[1]) + 160
c0 = (max(0, cx - S // 2), max(0, cy - S // 2)); crop = img.crop((c0[0], c0[1], c0[0] + S, c0[1] + S)); k = 1024 / S; crop_up = crop.resize((1024, 1024), Image.LANCZOS)
mask = Image.new("L", (1024, 1024), 0); ImageDraw.Draw(mask).rectangle([(BOX[0] - c0[0]) * k, (BOX[1] - c0[1]) * k, (BOX[2] - c0[0]) * k, (BOX[3] - c0[1]) * k], fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(8))
fixed = edit(crop_up, "In the masked area, replace the stove with an old Japanese earthen kamado exactly like image 2: a low rounded block of clay and white plaster standing on the floor, "
             "with one arched fire mouth at the front glowing with dying red embers, and an old iron pot set into the round opening on top. No metal stove, no legs, no grille, no chimney pipe. "
             "Keep everything else exactly the same: the dark night kitchen, moonlight, firewood.",
             SEED, (1024, 1024), JREF, noise_mask=mask.convert("RGB")).convert("RGB")
g = tpl("new_maid")
g["5"]["inputs"]["text"] = "mymaid25d, anime background art, 2.5D semi-realistic, realistic lighting and shading, old Japanese temple kitchen at midnight, earthen clay kamado stove with an arched fire mouth glowing with dying red embers, iron pot, dark, no people"
g["6"]["inputs"]["text"] = "flat color, lowres, blurry, metal stove, cast iron stove, legs, grille, chimney pipe, western, person, text, watermark"
g["8"]["inputs"]["seed"] = SEED + 1; g["10"]["inputs"]["filename_prefix"] = "jfix"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"jfix_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"jfixm_{SEED}.png", "channel": "red"}}
g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
p25 = run("comfyui_anima", g, ("ai-02/1", "ai-02/2")[SEED % 2], {f"jfix_{SEED}.png": b64(fixed), f"jfixm_{SEED}.png": b64(mask.convert("RGB"))}).convert("RGB").resize((1024, 1024))
back = p25.resize((S, S), Image.LANCZOS); m_small = mask.resize((S, S))
out = img.copy(); out.paste(back, c0, m_small); out.save(P / f"atago_sanro_03_full_s{SEED}.png")
W, H = out.size; w = round(H * 9 / 19.5)
for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
    out.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(P / f"atago_sanro_03_{pos}_s{SEED}.png")
log(SEED, "ok")
