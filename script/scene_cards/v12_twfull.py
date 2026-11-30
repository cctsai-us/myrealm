"""Duel v12 w5: twin tails on the WHOLE weapon-free maid figure (single person, her padded crop = the AnyPose frame, so Qwen keeps the framing);
plain Qwen-Image-Edit-2511 on ai-02/0, picture 2 = approved sprite head. Output mapped back to composite coords on white. Args: out_dir seed maid_rgba"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, SEED, P = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True); sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
REF = flat(Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo/maid_fight_jitte_v2.png")).crop((230, 60, 560, 390))
BOX = (60, 380, 700, 1130); x0, y0, x1, y1 = BOX; w, h = x1 - x0, y1 - y0; H = max(h, int(w * 1216 / 832)); W = int(H * 832 / 1216)
PROMPT = ("Change ONLY her hairstyle to TWO separate low twin ponytails like picture 2, each tied with a small red tie: the first ponytail is tied just below her near ear and "
          "hangs down beside her neck, the second ponytail is tied on the far side and sticks out behind the back of her neck. Both ponytails clearly visible and separate. "
          "Keep everything else in picture 1 exactly the same: her face, headband, robe, pose, raised empty fist, size, position and the white background.")
im = Image.open(P).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); flatc = bg.convert("RGB")
frame = Image.new("RGB", (W, H), "white"); frame.paste(flatc.crop(BOX), ((W - w) // 2, H - h)); frame = frame.resize((832, 1216), Image.LANCZOS)
def one(k):
    seed = SEED + k
    try:
        g = tpl("outfit_edit")
        g["21"]["inputs"]["image"] = f"tf1_{seed}.png"; g["22"]["inputs"]["image"] = f"tf2_{seed}.png"
        g["5"]["inputs"]["prompt"] = PROMPT; g["6"]["inputs"]["prompt"] = ""; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "duel12tf"
        ed = run("comfyui_edit", g, "ai-02/0", {f"tf1_{seed}.png": b64(frame), f"tf2_{seed}.png": b64(REF)}).convert("RGB").resize((W, H), Image.LANCZOS)
        out = Image.new("RGB", flatc.size, "white"); out.paste(ed, (x0 - (W - w) // 2, y0 - (H - h)))
        out.save(OUT / f"maid_twfull_{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, range(6)))
log("DONE")
