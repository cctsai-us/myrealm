"""v9 = multiref3 with the v9 skeleton (edit step only; 2.5D per fighter is a separate step). Documented Qwen-Image-Edit-2511 method for a two-person scene (model card: multi-person fusion of separate person images; community pose workflows:
skeleton as an extra reference): image1 = approved maid sprite, image2 = approved bandit sprite, image3 = my two-fighter clash skeleton; empty latent
(no side favoured). Then the mandatory Anima + mymaid25d 2.5D pass 0.55 and RMBG (ai-02/2). Edit on ai-02/0. New files. Args: out_dir seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEEDS = Path(sys.argv[1]), [int(s) for s in sys.argv[2:]]; sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
def white(p):
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); return bg.convert("RGB")
MAID, BAND = white(R / "maid_fight_jitte_v2.png"), white(R / "b01_naginata_25d_0.55.png")
PAIR = Image.new("RGB", (1536, 1024), "white")
for k, im in enumerate((MAID, BAND)):
    t = im.copy(); t.thumbnail((700, 980)); PAIR.paste(t, (60 + k * 768 + (700 - t.width) // 2, 1024 - t.height - 20))
SKEL = Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/duel_v9/skel9b_weap.png").convert("RGB")
PROMPT = ("Keep the same zoomed-out full-body framing as image 1: both people fully visible from head to feet, small in the frame. Make one picture of these two people fighting each other, with the two bodies posed exactly like the two stick figures in image 2. "
          "On the left: the woman on the left of image 1, exactly the same face, brown hair in low twin ponytails, white headband, clothes and her jitte (short iron rod with a small hook prong and a red grip); "
          "she stands in a low stance facing right, holding the jitte horizontally above her head in her right hand, her left hand a clenched fist in front of her chest; both of her hands are clearly visible. On the right: the man on the right of image 1, exactly the same white full-face mask, hair, indigo headband, "
          "clothes with green knee patches and his naginata (long wooden pole with one curved blade at the end); he stands facing left on the same flat ground as her and chops the naginata down at her with both hands on the pole. "
          "The naginata pole strikes against her jitte; both look at each other, real close combat, full body, side view, plain pure white background, no checkerboard pattern. The man holds ONLY the naginata: a long wooden pole as long as his body with a long, wide, gently curved single-edged blade (as long as a forearm) fixed on the tip, like image 1; no sword, no katana. The woman holds her jitte across, horizontally above her head, catching the naginata pole on it just behind the blade; the blade points past her head. Both feet of both people stand on the same ground line at the same scale. Image 2 also shows the weapons: brown line = naginata pole, white line = blade, gray line = jitte.")
def one(seed):
    try:
        g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"mr1_{seed}.png"; g["22"]["inputs"]["image"] = f"mr2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""
        g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1536, 1024
        g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "mref"
        raw = run("comfyui_edit", g, "ai-02/0", {f"mr1_{seed}.png": b64(PAIR), f"mr2_{seed}.png": b64(SKEL)}).convert("RGB")
        raw.save(OUT / f"v9b_mref_s{seed}.png"); log(seed, "raw ok"); return
        a = tpl("new_maid")
        a["5"]["inputs"]["text"] = ("mymaid25d, 2.5D semi-realistic, realistic lighting and shading, 2people, fighting, a young adult woman with brown low twin ponytails and white headband "
                                    "blocking with a short iron jitte with red grip, a man in a white full-face mask with indigo headband swinging a naginata, the naginata pole hits the jitte, "
                                    "dynamic close combat, full body, white background")
        a["6"]["inputs"]["text"] = "flat color, lowres, blurry, extra limbs, katana, sword, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair"
        a["8"]["inputs"]["seed"] = seed + 1; a["10"]["inputs"]["filename_prefix"] = "mref25"
        a["20"] = {"class_type": "LoadImage", "inputs": {"image": f"mr25_{seed}.png"}}; a["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a["8"]["inputs"]["latent_image"] = ["21", 0]; a["8"]["inputs"]["denoise"] = 0.55; del a["7"]
        a["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        a["31"] = {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "mref25w"}}
        a["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a, "ai-02/2", {f"mr25_{seed}.png": b64(raw)}).save(OUT / f"duel_mref3_25d_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
