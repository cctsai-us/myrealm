"""Owner 2026-11-26 "ok": the 3 rolled bandits (everything random: looks, expression, outfit). Step 1 = the person without
a mask, same way as the 100 maids (Anima merge + mymaid25d_anima_c_e3 @0.5), white background. Step 2 = Qwen-Image-Edit-2511
puts on the mask, image 2 = the Atago time thief's mask (old_mask_ref.png, gold crack + blue glow), recoloured/reshaped per
level; RMBG-2.0 alpha. All through gpu_mgmt. Args: bandits_dir."""
import base64, copy, json, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B = Path(sys.argv[1]); TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render"); INP = Path.home() / "dev/ComfyUI/input"
NEG = ("lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, maid, apron, multiple people, head out of frame, "
       "from above, high angle, from below, low angle, fisheye, dutch angle, side view, cropped feet, bare chest, cleavage, mask, sword, armor, ninja, kind smile, innocent, midriff, navel, exposed belly, crop top, miniskirt, short skirt, bare thighs, bare legs, revealing clothes")
SEX_NEG = {"male": "woman, girl, female", "female": "man, beard, mustache, male body, flat masculine chest, broad masculine shoulders"}
NEG_HAIR = "twintails, twin tails, double buns, bob cut, modern hairstyle, hair ornaments, ribbons in hair"
LOOK = {  # how the mask of each level differs from the reference (image 2)
 "blank": "exactly the same white mask as image 2",
 "black": "the same mask shape as image 2 but glossy black, keeping the gold crack and the blue glow in the eye slits",
 "crimson": "the same mask shape as image 2 but deep crimson red, keeping the gold crack and the blue glow in the eye slits",
 "fox": "a white Japanese fox (kitsune) mask with red markings, same style as image 2, keeping the gold crack from the forehead through the right eye and the blue glow in the eye slits",
 "oni": "a red Japanese oni demon mask with two short horns, same style as image 2, keeping the gold crack from the forehead through the right eye and the blue glow in the eye slits"}
RMBG = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
        "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
def tpl(name):
    g = copy.deepcopy(json.loads((TPL / f"{name}.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    return g
def run(g, path):
    out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 1800)
    path.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(path.name, "ok", flush=True)
ref = INP / "bandit_old_mask_ref.png"; shutil.copyfile(B / "old_mask_ref.png", ref)
try:
    def one(i, f):
        b = json.loads(f.read_text()); p, o = b["person"], b["outfit"]; sex = p["gender"]["id"]
        face = ", ".join(p[k]["en"] for k in ("face", "eye_shape", "eye_color", "brows", "skin", "hair_length", "hair_texture", "hair_color", "mole", "features") if p[k]["en"])
        b["prompt_person"] = (f"mymaid25d, 1{'man' if sex == 'male' else 'woman'}, solo, {b['region']['en']} {p['gender']['en']}, {p['age']['en']}, "
                              f"{p['figure']['en']} body, {'clearly female body, feminine figure and shoulders, ' if sex == 'female' else 'clearly male body, '}{o['hairstyle']['en']}, {p['height']['en']}, {p['expression']['en']}, slightly evil villain vibe, {face}, "
                              f"{o['color']['en']} {o['clothes']['en']}, {o['headwear']['en']}, holding {o['carry']['en']}, {o['footwear']['en']}, modest fully covered clothing, ankle-length robe, no exposed skin, Japan 1582, "
                              "full body, standing, front view, eye-level shot, whole body from head to feet, both feet visible, white background, 2.5D semi-realistic anime illustration")
        b["prompt_mask"] = (f"Put a mask on the person in image 1: {LOOK[b['level']['id']]}. The mask covers the whole face, no facial features visible. "
                            "Keep everything else in image 1 exactly the same: body, hair, headwear, clothes, items, pose, colours, white background and the art style.")
        b["seed"] = 4242100 + i; f.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        plain = B / f"{b['id']}_nomask.png"; masked = B / f"{b['id']}_{b['level']['id']}_mask.png"
        try:
            g = tpl("new_maid"); g["5"]["inputs"]["text"] = b["prompt_person"]; g["6"]["inputs"]["text"] = f"{NEG}, {SEX_NEG[sex]}, {NEG_HAIR}"
            g["8"]["inputs"]["seed"] = b["seed"]; g["10"]["inputs"]["filename_prefix"] = f"bandit2_{b['id']}"
            if not plain.exists(): run(g, plain)                     # step 1 (skip if made)
            src = INP / f"{b['id']}_src.png"; shutil.copyfile(plain, src)
            try:
                g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = src.name; g["22"]["inputs"]["image"] = ref.name
                g["5"]["inputs"]["prompt"] = b["prompt_mask"]; g["8"]["inputs"]["seed"] = b["seed"]
                g["10"]["inputs"]["filename_prefix"] = f"bandit2_{b['id']}_mask"; g["30"] = copy.deepcopy(RMBG); g["10"]["inputs"]["images"] = ["30", 0]
                run(g, masked)                                       # step 2
            finally:
                src.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001 - keep going with the next bandit
            print(b["id"], "failed", type(e).__name__, flush=True)
    with ThreadPoolExecutor(3) as ex:                                # one thread per bandit
        list(ex.map(lambda a: one(*a), [(i, f) for i, f in enumerate(sorted(B.glob("bandit_*.json"))) if not sys.argv[2:] or f.stem in sys.argv[2:]]))
finally:
    ref.unlink(missing_ok=True)
print("DONE", flush=True)
