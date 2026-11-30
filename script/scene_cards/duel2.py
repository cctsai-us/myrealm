"""Owner 2026-11-26: drawing both people from scratch changes hair/weapons/mask. Instead image 1 already CONTAINS both approved figures
(placed side by side); Qwen-Image-Edit only joins them into one fight moment and must keep every detail; then the Anima 2.5D pass
(0.5) and RMBG -> transparent PNG. Args: layout_png out_png seed"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
LAY, OUTP, SEED = sys.argv[1], sys.argv[2], int(sys.argv[3]); sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
try:
    duel = edit(Image.open(LAY).convert("RGB"), "Image 1 already shows the two fighters. Turn it into one moment of their fight: move them a little closer so the man's "
        "naginata blade meets the woman's short iron jitte between them. Change ONLY their arm and body positions slightly. Do NOT change anything else: "
        "same faces, same hair (her brown twin ponytails, his short black hair), same headbands (hers white, his dark indigo), same white mask with blue eye "
        "slits and gold crack, same clothes and colours, same weapons (her short jitte with red grip, his naginata), same sandals, same art style, white "
        "background, both full bodies visible, no blood.", SEED, (1344, 768))
    duel.save(OUTP.replace(".png", "_flat.png"))
    P = ("2people, young woman with brown twin ponytails and white headband in a tucked-up kosode holding a short jitte, versus a man in a smooth white full-face "
         "mask with blue glowing eye slits, dark indigo headband and blue kosode holding a naginata, duel, white background")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {P}, {DRESS}, 2.5D semi-realistic anime illustration"; g["6"]["inputs"]["text"] = NEG + ", scenery, background"
    g["8"]["inputs"]["seed"] = SEED + 1; g["10"]["inputs"]["filename_prefix"] = "duel2"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"d2_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.5; del g["7"]; g["30"] = RMBG("9"); g["10"]["inputs"]["images"] = ["30", 0]
    run("comfyui_anima", g, "ai-02/2", {f"d2_{SEED}.png": b64(duel.convert("RGB").resize((1344, 768)))}).save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
