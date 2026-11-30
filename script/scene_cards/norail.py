"""02a: the metal handrail survived (not 1582). Qwen-Image-Edit removes it on a ~1.5 MP copy (comfyui_edit), Anima 2.5D pass 0.3
(comfyui_anima) + RealESRGAN x4 in the same graph, scaled to 5504x8256. New file only. Args: in_png out_png"""
import sys
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
IN, OUTP = sys.argv[1], sys.argv[2]; sys.argv = ["chain", "bandit", str(Path(OUTP).parent)]
exec(src.split("def save(im, name)")[0])
try:
    big = Image.open(IN).convert("RGB"); W, H = big.size; small = big.resize((1008, 1512), Image.LANCZOS)
    ed = edit(small, "Remove the metal handrail and its posts completely. Where it was, continue the mossy stone wall, stone steps and plants naturally. "
              "Change nothing else: same stairs, trees, red maple leaves, light, colours and painting style.", 1584701, (1008, 1512))
    g = tpl("new_maid")
    g["5"]["inputs"]["text"] = ("mymaid25d, old stone stairs on a mountain slope, red maple leaves, moss, 2.5D semi-realistic painted background, realistic lighting and depth, "
                                "detailed textures rendered as a digital painting, not a photograph, Japan 1582, no people, no handrails, no railings")
    g["6"]["inputs"]["text"] = "photo, photorealistic, people, text, watermark, lowres, blurry, metal handrail, railing, stainless steel"
    g["8"]["inputs"]["seed"] = 1584702; g["10"]["inputs"]["filename_prefix"] = "norail"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": "norail.png"}}; g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["8"]["inputs"]["latent_image"] = ["21", 0]; g["8"]["inputs"]["denoise"] = 0.3; del g["7"]
    g["40"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "RealESRGAN_x4plus.pth"}}
    g["41"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["40", 0], "image": ["9", 0]}}; g["10"]["inputs"]["images"] = ["41", 0]
    out = run("comfyui_anima", g, None, {"norail.png": b64(ed.convert("RGB").resize((1008, 1512)))}).convert("RGB")
    out.resize((W, H), Image.LANCZOS).save(OUTP); log(Path(OUTP).name, "ok")
except Exception as e:  # noqa: BLE001
    log("failed", type(e).__name__, str(e)[:200])
