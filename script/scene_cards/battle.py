"""Owner 2026-11-26 "try to gen a fighting scene of both maid and bandit with weapons": image 1 = the maid (era light outfit, jitte),
image 2 = bandit_01 (mask, naginata); Qwen-Image-Edit composes them fighting on Mount Atago (comfyui_edit ai-02/0), then the Anima
2.5D pass (comfyui_anima ai-02/2, denoise 0.4). Args: maid_png bandit_png out_png seed setting"""
import sys
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
MAID, BANDIT, OUTP, SEED, WHERE = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]; exec(src.split("def save(im, name)")[0])   # EDIT = ai-02/0
try:
    scene = edit(Image.open(MAID).convert("RGBA").resize((832, 1216)),
        f"A dynamic battle scene {WHERE}, Japan 1582. On the left, the young woman from image 1 fights with her short iron jitte truncheon (same face, hair, "
        "white headband, tucked-up kosode with tasuki cord, shin wraps, sandals). On the right, the masked man from image 2 attacks with his naginata held in "
        "both hands (same white mask with blue glowing eye slits and gold crack, dark indigo headband, black hair, blue kosode, patched momohiki trousers, shin "
        "wraps). They face each other mid-clash, the naginata blade blocked by the jitte, dust and motion lines, dramatic light. Both full bodies visible. "
        "No blood, no injury. 2.5D semi-realistic anime game illustration.", SEED, (1344, 768), Image.open(BANDIT).convert("RGB"))
    g_prompt = (f"a young woman with brown twin ponytails in a white headband and tucked-up kosode fighting with a short jitte against a masked man with a white "
                f"mask, indigo headband and blue kosode wielding a naginata, battle scene {WHERE}, Japan 1582, dynamic action, no blood")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {g_prompt}, {DRESS}, 2.5D semi-realistic anime illustration"   # scene: no white background
    g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = SEED + 1; g["10"]["inputs"]["filename_prefix"] = "battle"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"bt_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.55; del g["7"]
    out = run("comfyui_anima", g, "ai-02/2", {f"bt_{SEED}.png": b64(scene.convert("RGB").resize((1344, 768)))})
    out.save(OUTP); scene.save(OUTP.replace(".png", "_flat.png")); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
