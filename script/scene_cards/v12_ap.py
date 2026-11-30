"""Duel v12 (X-cross layout C_s1661001): same as v10_anypose (merged AnyPose, ai-02/1) with prompts for this layout. Duel v10 step 2: AnyPose (Qwen-Image-Edit-2511 + lightning, base & helper LoRA 0.7, model card prompt) puts each APPROVED figure
(image 1) into its single-person pose reference (image 2). One figure per job (AnyPose fails with 2 people). Args: out_dir card role ref_png seed..."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
OUT, CARD, ROLE, REFP, SEEDS = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]), [int(s) for s in sys.argv[5:]]; sys.argv = ["chain", "bandit", str(OUT)]
exec(src.split("def save(im, name)")[0])
R = Path("/media/cctsai/ai-data-02/cctsai/myrealm/era_redo")
FIG = flat(Image.open(R / ("maid_fight_jitte_v2.png" if ROLE == "maid" else "b01_naginata_25d_0.55.png")))
POSE = Image.open(REFP).convert("RGB").resize((832, 1216))
CARD_PROMPT = ("Make the person in image 1 do the exact same pose of the person in image 2. Changing the style and background of the image of the person in image 1 is undesirable, "
               "so don't do it. The new pose should be pixel accurate to the pose we are trying to copy. The position of the arms and head and legs should be the same as the pose we are "
               "trying to copy. Change the field of view and angle to match exactly image 2. Head tilt and eye gaze pose should match the person in image 2. "
               "Remove the background of image 2, and replace it with the background of image 1.")
EXTRA = {"bandit": " The man in image 1 keeps his smooth white full-face mask with the thin gold crack through the right eye, his dark indigo headband, messy black hair, blue-green kosode with the collar closed, "
                   "white trousers with green knee patches, white shin wraps and straw sandals. He is LEAPING in the air like the person in image 2, both feet off the ground, holding his own naginata "
                   "from image 1 with both hands far apart on the long wooden pole, the curved blade at the far end pointing down to the left.",
         "maid": " The woman in image 1 keeps her face, her plain white hachimaki headband, brown hair in two low twin ponytails, her one long light blue-white kosode robe reaching her ankles (no trousers), "
                 "orange sash, white shin wraps and straw sandals. She is in the same LOW deep lunge as the person in image 2: front knee deeply bent, rear leg stretched far back, body low. "
                 "Her right arm is raised high like the person in image 2, her right fist holding her own jitte from image 1 pointing straight UP; her left arm is flung back behind her, left hand open and empty. "
                 "Both hands have five fingers."}[ROLE]
def one(seed):
    try:
        g = tpl("outfit_edit")
        if os.environ.get("MERGED"):                                   # AnyPose base+helper @0.7 baked in (no per-job LoRA patching)
            g["1"]["inputs"]["unet_name"] = "qwen_image_edit_2511_fp8_scaled_lightning_4steps_anypose07_merged.safetensors"
        else:
            g["60"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "anypose_2511_base.safetensors", "strength_model": 0.7}}
            g["61"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["60", 0], "lora_name": "anypose_2511_helper.safetensors", "strength_model": 0.7}}
            g["4"]["inputs"]["model"] = ["61", 0]
        g["21"]["inputs"]["image"] = f"ap1_{ROLE}_{seed}.png"; g["22"]["inputs"]["image"] = f"ap2_{ROLE}_{seed}.png"
        g["5"]["inputs"]["prompt"] = CARD_PROMPT + EXTRA; g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = "anyp"
        im = run("comfyui_edit", g, CARD, {f"ap1_{ROLE}_{seed}.png": b64(FIG), f"ap2_{ROLE}_{seed}.png": b64(POSE)}).convert("RGB")
        im.save(OUT / f"ap12_{ROLE}_{REFP.stem}_s{seed}{'_mg' if os.environ.get('MERGED') else ''}.png"); log(ROLE, REFP.stem, seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(ROLE, seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(2) as ex: list(ex.map(one, SEEDS))
log("DONE")
