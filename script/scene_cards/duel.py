"""Owner 2026-11-26 "FIX THE FIGHT SCENE - NO BG, TRANSPARENT, JUST TWO FIGHTING EACH OTHER": image 1 = the maid sprite, image 2 = the
bandit sprite; Qwen-Image-Edit draws only the two of them fighting on plain white (comfyui_edit ai-02/0), then the Anima 2.5D pass
(denoise 0.55, comfyui_anima ai-02/2) and RMBG -> transparent PNG. New files only. Args: maid_png bandit_png out_png seed"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
MAID, BANDIT, OUTP, SEED = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
KEEP = ("Keep each person exactly as in their picture. The woman from image 1: brown hair in two low twin ponytails, white hachimaki headband, "
        "light blue-white kosode tucked up with a tasuki cord, orange sash, shin wraps, sandals, holding her short iron jitte with a red grip. "
        "The man from image 2: smooth flat white full-face mask with narrow blue-glowing eye slits and a thin gold crack through the right eye, "
        "dark indigo headband, short black hair, blue kosode, loose white momohiki trousers with green knee patches, white shin wraps, straw sandals, "
        "holding his naginata in both hands.")
try:
    duel = edit(Image.open(MAID).convert("RGBA").resize((832, 1216)),
        "Draw only these two people fighting each other on a plain white background, nothing else: the woman from image 1 on the left blocks with her jitte "
        "as the masked man from image 2 on the right thrusts his naginata at her; dynamic mid-action poses, facing each other, both full bodies from head to feet "
        "visible, no ground, no scenery, no blood. " + KEEP, SEED, (1344, 768), Image.open(BANDIT).convert("RGB"))
    duel.save(OUTP.replace(".png", "_flat.png"))
    P = ("2people, a young woman with brown twin ponytails, white headband and tucked-up kosode blocking with a short jitte, fighting a man in a smooth white "
         "full-face mask with blue glowing eye slits, indigo headband, blue kosode and white momohiki trousers thrusting a naginata, dynamic duel, plain white background")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {P}, {DRESS}, 2.5D semi-realistic anime illustration"; g["6"]["inputs"]["text"] = NEG + ", scenery, ground, background"
    g["8"]["inputs"]["seed"] = SEED + 1; g["10"]["inputs"]["filename_prefix"] = "duel"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"du_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]; g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]
    out = run("comfyui_anima", g, "ai-02/2", {f"du_{SEED}.png": b64(duel.convert("RGB").resize((1344, 768)))})
    out.save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
