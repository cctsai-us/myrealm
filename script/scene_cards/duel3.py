"""Owner 2026-11-26 "OK": duel with identity + weapons locked. image 1 = layout of the two approved figures; latent noise mask lets the
model change only bodies/arms (heads and both weapons are protected); Qwen-Image-Edit (comfyui_edit ai-02/0), then Anima 2.5D pass 0.45
with the same protection pasted back, RMBG. Args: layout paintmask out seed"""
import sys
from pathlib import Path
from PIL import Image, ImageFilter
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain.py").read()
LAY, PM, OUTP, SEED = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
lay = Image.open(LAY).convert("RGB"); pm = Image.open(PM).convert("L")
try:
    duel = edit(lay, "Make these two people fight each other in one natural moment: the man thrusts his naginata toward the woman and she blocks it with her short "
                "jitte; adjust only their bodies, arms and legs so the pose looks natural. Keep their heads, faces, mask, hair, headbands, clothes, colours and both "
                "weapons exactly as they are. White background, no blood.", SEED, (1344, 768), None, pm)
    keep = Image.eval(pm, lambda v: 255 - v).filter(ImageFilter.GaussianBlur(2))
    duel = Image.composite(lay, duel.convert("RGB").resize(lay.size), keep); duel.save(OUTP.replace(".png", "_flat.png"))
    P = ("2people, young woman with brown twin ponytails and white headband in a tucked-up kosode blocking with a short jitte, man in a smooth white full-face mask "
         "with blue glowing eye slits, dark indigo headband and blue kosode thrusting a naginata, duel, white background")
    g = tpl("new_maid"); g["5"]["inputs"]["text"] = f"mymaid25d, {P}, {DRESS}, 2.5D semi-realistic anime illustration"; g["6"]["inputs"]["text"] = NEG + ", scenery, background"
    g["8"]["inputs"]["seed"] = SEED + 1; g["10"]["inputs"]["filename_prefix"] = "duel3"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"d3_{SEED}.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.45; del g["7"]
    out = run("comfyui_anima", g, "ai-02/2", {f"d3_{SEED}.png": b64(duel)}).convert("RGB").resize(lay.size)
    out = Image.composite(duel, out, keep)                                            # heads and weapons stay as approved
    rgba = out.convert("RGBA"); a = Image.eval(out.convert("L"), lambda v: 0 if v > 246 else 255).filter(ImageFilter.MedianFilter(5)); rgba.putalpha(a)
    rgba.save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
