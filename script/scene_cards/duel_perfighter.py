"""2.5D pass PER FIGHTER at sprite scale (the way the approved sprites were made): each fighter is cropped from the multi-reference clash, enlarged to
1216 px tall and re-rendered by Anima + mymaid25d at 0.5 with the full identity_lock in the prompt; crops are put back with feathered edges; RMBG.
maid -> ai-02/1, bandit -> ai-02/2, cut-out -> ai-02/3. New files. Args: dir raw_stem seed"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, STEM, SEED = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]); sys.argv = ["chain", "bandit", str(P)]; exec(src.split("def save(im, name)")[0])
DATA = Path("/home/cctsai/dev/myrealm/backend/data")
ML = json.load(open(DATA / "figures/maids/01a211aa-8d77-77c3-bb92-7e519576e672/maid.json"))["identity_lock"]
BL = json.load(open(DATA / "figures/rift/bandits/bandit_01.json"))["identity_lock"]
raw = Image.open(P / f"{STEM}.png").convert("RGB")
CROPS = {"maid": ((330, 200, 770, 900), "ai-02/1",
                  f"mymaid25d, 1girl, young adult woman, {ML['hair']}, {ML['headwear']}, white kosode, orange sash, holding a jitte: {ML['weapon']}, blocking, fighting stance, "
                  "a wooden pole crosses in front of her, full body, white background"),
         "bandit": ((775, 20, 1215, 900), "ai-02/2",
                    f"mymaid25d, 1boy, man, {BL['hair']}, {BL['headwear']}, wearing a {BL['mask']}, {BL['outfit']}, swinging a naginata down with both hands: {BL['weapon']}, "
                    "fighting stance, full body, white background")}
def one(who):
    box, gpu, words = CROPS[who]; crop = raw.crop(box); H = 1216; W = round(crop.width * H / crop.height / 16) * 16; up = crop.resize((W, H), Image.LANCZOS)
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = "2.5D semi-realistic, realistic lighting and shading, " + words
    g["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, katana, sword, surgical mask, mouth mask, ponytail on the man, extra weapons, bare skin, text, watermark, blonde hair"
    g["8"]["inputs"]["seed"] = SEED + (1 if who == "maid" else 2); g["10"]["inputs"]["filename_prefix"] = "pf"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"pf_{who}_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]
    out = run("comfyui_anima", g, gpu, {f"pf_{who}_{SEED}.png": b64(up)}).convert("RGB").resize(crop.size, Image.LANCZOS); out.save(P / f"{STEM}_pf_{who}_s{SEED}.png")
    return who, box, out
with ThreadPoolExecutor(2) as ex: parts = list(ex.map(one, ["maid", "bandit"]))
full = raw.copy()
for who, box, out in parts:
    m = Image.new("L", out.size, 0); ImageDraw.Draw(m).rectangle([12, 12, out.width - 13, out.height - 13], fill=255); full.paste(out, box[:2], m.filter(ImageFilter.GaussianBlur(6)))
full.save(P / f"{STEM}_pf_full_s{SEED}.png")
c = {"1": {"class_type": "LoadImage", "inputs": {"image": f"pfc_{SEED}.png"}},
     "30": {"class_type": "RMBG", "inputs": {"image": ["1", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
            "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}},
     "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": "pfc"}}}
run("comfyui_image", c, "ai-02/3", {f"pfc_{SEED}.png": b64(full)}).convert("RGBA").save(P / f"{STEM}_pf_final_s{SEED}.png"); log(SEED, "ok")
