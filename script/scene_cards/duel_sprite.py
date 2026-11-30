"""Duel from the APPROVED sprites (identity, mask, outfit, weapon already right): each fighter re-posed ALONE by Qwen-Image-Edit (maid on ai-02/0,
bandit on ai-02/1, in parallel), then each gets the Anima + mymaid25d 2.5D pass 0.55 + RMBG (ai-02/2); then pairs are placed facing each other with
the weapons overlapping. New files. Args: out_dir"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, WHO, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(x) for x in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(OUT)]; exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
def flatp(p):
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); return bg.convert("RGB")
JOBS = {"maid": (flatp(R / "maid_fight_jitte_v2.png"), "ai-02/0",
                 "Change only her pose: she lunges forward to the right in a deep fighting stance, raising her jitte high above her head with her right hand to block a heavy blow "
                 "coming down from the upper right, left hand clenched in front of her chest, determined face looking up-right. Keep her face, hair, white headband, clothes, "
                 "colours and her jitte (short iron rod, small hook prong, red grip) exactly the same. Full body, plain white background.",
                 "mymaid25d, 1girl, solo, young adult woman, brown hair in two low twin ponytails, white hachimaki headband, light blue-white kosode tucked up, orange sash, "
                 "raising a short iron jitte with red grip overhead to block, fighting stance, full body, white background"),
        "bandit": (flatp(R / "b01_naginata_25d_0.55.png"), "ai-02/1",
                   "Change only his pose: he lunges to the left and swings his naginata down hard with both hands from above his head, the pole slanting down to the left toward "
                   "an opponent on the left, body leaning forward aggressively. Keep his mask, hair, headband, clothes, colours and his naginata (long wooden pole, one curved blade "
                   "at the far end) exactly the same. Full body, plain white background.",
                   "mymaid25d, 1boy, solo, man in a smooth white full-face mask with gold crack, short messy black hair, dark indigo headband, blue-green kosode, white trousers, "
                   "swinging a naginata down with both hands, fighting stance, full body, white background")}
def one(a):
    who, seed = a; base, gpu, prompt, words = JOBS[who]
    try:
        g_size = (1024, 1024)
        im = base.copy(); im.thumbnail(g_size); canvas = Image.new("RGB", g_size, "white"); canvas.paste(im, ((g_size[0] - im.width) // 2, (g_size[1] - im.height) // 2))
        posed = edit(canvas, prompt, seed, g_size).convert("RGB"); posed.save(OUT / f"{who}_posed_s{seed}.png")
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = words
        g["6"]["inputs"]["text"] = "photo, lowres, blurry, extra limbs, extra weapons, katana, sword, bare skin, revealing clothes, text, watermark, blonde hair"
        g["8"]["inputs"]["seed"] = seed + 1; g["10"]["inputs"]["filename_prefix"] = "dsp"
        g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"dsp_{who}_{seed}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
        g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        g["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", g, "ai-02/2", {f"dsp_{who}_{seed}.png": b64(posed)}).save(OUT / f"{who}_posed25d_s{seed}.png"); log(who, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(who, seed, "failed", type(e).__name__, str(e)[:200])

EDIT = JOBS[WHO][1]   # one process per fighter, so the edit card is fixed per process
with ThreadPoolExecutor(4) as ex: list(ex.map(one, [(WHO, s_) for s_ in SEEDS]))
log("DONE")
