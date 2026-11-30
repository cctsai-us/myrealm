"""Duel v10 step 3: 2.5D pass (Anima + mymaid25d 0.5, denoise DEN) on ONE AnyPose figure (832x1216), doc recipe; protected region
(head/mask box and weapon pixels found by colour) held by SetLatentNoiseMask and pasted back (2 px feather); then RMBG alpha (comfyui_image, no gpu_id).
Protected things are not named in the prompt. Args: in_png role den seed"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
IN, ROLE, DEN, SEED = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); sys.argv = ["chain", "bandit", str(IN.parent)]
exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
ML = json.load(open(DATA / "figures/maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
BL = json.load(open(DATA / "figures/rift/bandits/bandit_01.json"))["identity_lock"]
raw = Image.open(IN).convert("RGB").resize((832, 1216)); a = np.asarray(raw).astype(int); r, g_, b = a[..., 0], a[..., 1], a[..., 2]
mx, mn = a.max(-1), a.min(-1)
steel = (mx - mn < 28) & (mx > 120) & (mx < 245)                     # grey/silver blade or iron rod (not the white bg)
dark = (mx < 70)                                                       # dark pole / jitte rod
red = (r > 140) & (g_ < 80) & (b < 80)                                 # jitte red grip
bg = ndimage.binary_dilation(mn > 225, iterations=2)                    # white/near-white background (+ edge)
lab0, _ = ndimage.label(mn > 215); edge = set(np.unique(np.concatenate([lab0[0], lab0[-1], lab0[:, 0], lab0[:, -1]]))) - {0}
bg = bg | np.isin(lab0, list(edge))                                    # anything light connected to the border
keep = (steel | dark | red) & ~bg
keep = ndimage.binary_opening(keep, iterations=1)
lab, n = ndimage.label(keep); sizes = ndimage.sum(keep, lab, range(1, n + 1))
keep = np.isin(lab, 1 + np.nonzero((sizes > 400) & (sizes < 60000))[0])                    # weapon-sized parts only
keep = ndimage.binary_dilation(keep, iterations=4)
m = Image.fromarray((keep * 255).astype(np.uint8))
if ROLE == "bandit":                                                   # mask: white face block under the headband = protect head box
    wh = (mn > 215) & (np.abs(r - b) < 25)
    lab2, n2 = ndimage.label(wh); edge2 = set(np.unique(np.concatenate([lab2[0], lab2[-1], lab2[:, 0], lab2[:, -1]]))) - {0}
    cand = [i for i in range(1, n2 + 1) if i not in edge2]
    cand = [(int((lab2 == i).sum()), i) for i in cand]; cand = [c for c in cand if 1500 < c[0] < 40000]
    if cand:
        yy, xx = np.nonzero(lab2 == max(cand)[1]); ImageDraw.Draw(m).rectangle((xx.min() - 14, yy.min() - 14, xx.max() + 14, yy.max() + 14), fill=255)
import os
if os.environ.get("KEEP"):                                           # measured boxes / polylines override the colour guess
    m = Image.new("L", raw.size, 0); dk = ImageDraw.Draw(m)
    for bx in os.environ["KEEP"].split():
        if bx.startswith("L:"):
            _, pts, w = bx.split(":"); v = [int(x) for x in pts.split(",")]; dk.line(list(zip(v[::2], v[1::2])), fill=255, width=int(w), joint="curve")
        else: dk.rectangle(tuple(int(v) for v in bx.split(",")), fill=255)
m.save(IN.with_name(IN.stem + f"_keep.png"))
import os
if os.environ.get("MASKONLY"): raise SystemExit
NEG = ("bare legs, bare thighs, exposed legs, open robe, short robe, miniskirt, " if ROLE == "maid" else "") + ("wrist guards, wristbands, bracers, black belt, black sash, " if ROLE == "bandit" else "") + ("trousers on the woman, pants on the woman, hakama, short jacket, turquoise jacket, looking at viewer, front view face, " if ROLE == "maid" else "") + "spear tip on the pole end, second blade, board, plank, flat color, lowres, blurry, extra limbs, extra arms, extra hands, extra fingers, katana, sword, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair, boots, shoes"
WORDS = {"maid": f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 1girl, young adult woman, {ML['hair']}, {ML['headwear']}, "
                 "one long light blue-white kosode robe reaching her shins and fully covering her legs, no trousers, orange sash, white shin wraps, straw sandals, wide fighting stance, right arm raised above her head, left hand in front of her chest, full body, white background",
         "bandit": f"mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 1boy, man, {BL['hair']}, {BL['headwear']}, "
                   "blue kosode, tan-brown cloth sash, bare forearms, loose white trousers with green knee patches, white shin wraps, straw sandals, both arms raised above his head, chopping stance, full body, white background"}[ROLE]
g = tpl("new_maid"); g["5"]["inputs"]["text"] = WORDS; g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = "v10p"
g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"v10p_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
g["22"] = {"class_type": "LoadImageMask", "inputs": {"image": f"v10pm_{SEED}.png", "channel": "red"}}
g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["22", 0]}}
g["8"]["inputs"]["latent_image"] = ["23", 0]; g["8"]["inputs"]["denoise"] = DEN; del g["7"]
out = run("comfyui_anima", g, os.environ.get("ACARD", "ai-02/2"), {f"v10p_{SEED}.png": b64(raw), f"v10pm_{SEED}.png": b64(Image.eval(m, lambda v: 255 - v).convert("RGB"))}).convert("RGB").resize(raw.size)
out.paste(raw, (0, 0), m.filter(ImageFilter.GaussianBlur(2)))
_l, _ = ndimage.label(mn > 232); _e = set(np.unique(np.concatenate([_l[0], _l[-1], _l[:, 0], _l[:, -1]]))) - {0}
_bg = ndimage.binary_erosion(np.isin(_l, list(_e)), iterations=6)        # original background (6 px away from the figure)
out.paste(raw, (0, 0), Image.fromarray((_bg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)))   # nothing new may grow outside the figure
tag = IN.with_name(f"{IN.stem}_25d{int(DEN*100)}_s{SEED}"); out.save(f"{tag}_rgb.png")
c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"v10c_{SEED}.png"}}, "30": RMBG("1"), "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "v10c"}}}
run("comfyui_image", c, None, {f"v10c_{SEED}.png": b64(out)}).convert("RGBA").save(f"{tag}.png"); log(IN.stem, "ok", tag.name)
