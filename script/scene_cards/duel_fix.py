"""Fix the weapons in the pose-controlled duel (step1 got the clash right but the weapons wrong): Qwen-Image-Edit (ai-02/0) with one reference sheet
(left = real jitte photo, right = approved naginata item), then Anima + mymaid25d 2.5D pass 0.55 + RMBG alpha (ai-02/2). New files. Args: dir jitte_ref seed..."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
src = open("/home/cctsai/dev/myrealm/script/scene_cards/chain2.py").read()
P, JREF, SEEDS = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]; sys.argv = ["chain", "bandit", str(P)]
exec(src.split("def save(im, name)")[0]); EDIT = "ai-02/0"
j = Image.open(JREF).convert("RGB"); n = Image.open("/media/cctsai/ai-data-02/cctsai/myrealm/items/weapon_naginata.png").convert("RGB")
j.thumbnail((512, 1024)); n.thumbnail((512, 1024)); ref = Image.new("RGB", (1024, 1024), "white"); ref.paste(j, (0, 0)); ref.paste(n, (512, 0)); ref.save(P / "weapon_ref_sheet.png")
PROMPT = ("Keep both people, their poses, faces, hair, mask, clothes and the clash exactly the same; only replace what they hold. "
          "The woman on the left holds ONE jitte in her right hand, exactly like the left weapon in image 2: a short iron rod about forearm length with one small hook prong near the handle and a red wrapped grip; she blocks with it. "
          "The masked man on the right holds ONE naginata with both hands apart, exactly like the right weapon in image 2: a long wooden pole with one gently curved blade at the far end. "
          "The naginata pole presses against her jitte. Remove every sword and every other weapon, including any sword at the belt. No katana. Plain white background.")
def one(seed):
    try:
        raw = Image.open(P / f"duel_pose_step1_s{seed}.png").convert("RGB")
        fixed = edit(raw, PROMPT, seed + 7, (1536, 1024), ref).convert("RGB"); fixed.save(P / f"duel_pose_weapons_s{seed}.png"); log(seed, "weapons ok")
        a = tpl("new_maid")
        a["5"]["inputs"]["text"] = ("mymaid25d, two people fighting, a young woman with brown low twin ponytails and white headband blocking with a short iron jitte, "
                                    "a masked male bandit pressing a naginata pole against it, dynamic action, full body, white background")
        a["6"]["inputs"]["text"] = "photo, lowres, blurry, extra limbs, katana, sword, extra weapons, bare skin, revealing clothes, text, watermark, blonde hair"
        a["8"]["inputs"]["seed"] = seed + 1; a["10"]["inputs"]["filename_prefix"] = "duelfix25"
        a["20"] = {"class_type": "LoadImage", "inputs": {"image": f"df25_{seed}.png"}}; a["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
        a["8"]["inputs"]["latent_image"] = ["21", 0]; a["8"]["inputs"]["denoise"] = 0.55; del a["7"]
        a["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
                   "invert_output": False, "refine_foreground": True, "background": "Alpha", "background_color": "#222222"}}
        a["10"]["inputs"]["images"] = ["30", 0]
        run("comfyui_anima", a, "ai-02/2", {f"df25_{seed}.png": b64(fixed)}).save(P / f"duel_pose_final_s{seed}.png"); log(seed, "ok")
    except Exception as e:  # noqa: BLE001
        log(seed, "failed", type(e).__name__, str(e)[:200])
with ThreadPoolExecutor(4) as ex: list(ex.map(one, SEEDS))
log("DONE")
