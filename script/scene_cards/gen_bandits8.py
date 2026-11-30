"""Owner 2026-11-26 "ok" (archetype first): draw the rolled bandits in parallel threads through gpu_mgmt.
Step 1 = the person without a mask, same way as the 100 maids (Anima merge + mymaid25d_anima_c_e3 @0.5), white background.
Step 2 = Qwen-Image-Edit-2511 puts on the level's mask; image 2 = the Atago time thief's mask (gold crack, blue glow);
the mask fits the person's own face, straight, hair in front kept, full body kept; RMBG-2.0 alpha. Args: bandits_dir [ids...]"""
import base64, copy, json, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B = Path(sys.argv[1]); TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render"); INP = Path.home() / "dev/ComfyUI/input"
NEG = ("lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, maid, apron, multiple people, head out of frame, "
       "from above, high angle, from below, low angle, fisheye, dutch angle, side view, cropped feet, mask, sword, katana, weapon, armor, ninja, "
       "kind smile, innocent, midriff, navel, exposed belly, crop top, miniskirt, short skirt, bare thighs, revealing clothes, cleavage, bare chest, open chest, exposed chest, pectorals, abs, open kimono, tight leggings, spandex, bodysuit, crotch bulge, bare legs, "
       "twintails, double buns, bob cut, modern hairstyle, hair ornaments, ribbons in hair, modern clothes")
SEX_NEG = {"male": "woman, girl, female, breasts", "female": "man, beard, mustache, male body, flat masculine chest, broad masculine shoulders"}
LOOK = {"blank": "exactly the same white mask as image 2",
        "black": "the same mask as image 2 but glossy black, keeping the gold crack and the blue glow in the eye slits",
        "crimson": "the same mask as image 2 but deep crimson red, keeping the gold crack and the blue glow in the eye slits",
        "fox": "a white Japanese fox (kitsune) mask with red markings in the style of image 2, keeping the gold crack from the forehead through the right eye and the blue glow",
        "oni": "a red Japanese oni demon mask with two short horns in the style of image 2, keeping the gold crack from the forehead through the right eye and the blue glow"}
RMBG = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
        "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
def tpl(name):
    g = copy.deepcopy(json.loads((TPL / f"{name}.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    return g
def run(g, path):
    for attempt in range(3):                                         # a job gpu_mgmt let expire in its queue is sent again
        try:
            out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 3600); break
        except gpu_mgmt.GpuUnavailable as e:
            print(path.name, "retry", e.reason, str(e)[:400], flush=True)   # gpu_mgmt error text (ComfyUI validation, no secrets)
            if e.reason != "no_gpu" or attempt == 2: raise
    path.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(path.name, "ok", flush=True)
def one(i, f, ref):
    b = json.loads(f.read_text()); p, o = b["person"], b["outfit"]; sex = p["gender"]["id"]
    face = ", ".join(p[k]["en"] for k in ("face", "eye_shape", "eye_color", "brows", "skin", "hair_length", "hair_texture", "hair_color", "mole", "features") if k in p and p[k]["en"])
    body = "clearly female body, feminine figure and shoulders" if sex == "female" else "clearly male body"
    b["prompt_person"] = (f"mymaid25d, 1{'man' if sex == 'male' else 'woman'}, solo, {b['region']['en']} {p['gender']['en']}, {p['age']['en']}, "
                          f"{p['figure']['en']} body, {body}, {p['height']['en']}, {p['expression']['en']}, slightly evil villain vibe, {face}, {o['hairstyle']['en']}, "
                          f"{o['color']['en']} {o['clothes']['en']}, {o['headwear']['en']}, holding {o['carry']['en']}, {o['footwear']['en']}, modest fully covered clothing, kimono collar fully closed up to the neck, the main kimono reaches the ankles and covers the legs completely, "
                          "Japan 1582, full body, standing, front view, eye-level shot, whole body from head to feet, both feet visible, white background, 2.5D semi-realistic anime illustration")
    keep = f"{p['hair_color']['en']} hair, {o['hairstyle']['en']}, {o['headwear']['en']}"   # what image 1 must keep on the head
    b["prompt_mask"] = (f"Take only the mask object from image 2 and put it on the face of the person in image 1: {LOOK[b['level']['id']]}. "
                        "Copy nothing else from image 2. Keep the person's own hair exactly as in image 1 (same colour, length and style) and keep any "
                        "headband, hood, hat or cloth on the head exactly as in image 1. "
                        f"The mask is shaped to fit this person's own {p['face']['en']} exactly: "
                        "same width as the face, outline follows the jaw and cheeks, perfectly straight and centred, level with the eyes, not tilted. "
                        "Any hair in front of the face (bangs, side locks) and any headwear stay in front of the mask. No facial features visible. "
                        "Output the whole image 1 at the same size and framing: full body from head to feet, same position, do not zoom in or crop. "
                        "Keep everything else exactly the same: body, hair, clothes, items, pose, colours, white background, art style.")
    b["seed"] = 1582200 + i; f.write_text(json.dumps(b, ensure_ascii=False, indent=2))
    plain = B / f"{b['id']}_nomask.png"; masked = B / f"{b['id']}_{b['level']['id']}_mask.png"
    try:
        if not plain.exists():  # step 1 only when missing
            g = tpl("new_maid"); g["5"]["inputs"]["text"] = b["prompt_person"]; g["6"]["inputs"]["text"] = f"{NEG}, {SEX_NEG[sex]}"
            g["8"]["inputs"]["seed"] = b["seed"]; g["10"]["inputs"]["filename_prefix"] = f"bandit5_{b['id']}"; run(g, plain)
        src = INP / f"{b['id']}_src5.png"; shutil.copyfile(plain, src)
        try:
            g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = src.name; g["22"]["inputs"]["image"] = ref.name
            g["5"]["inputs"]["prompt"] = b["prompt_mask"]; g["8"]["inputs"]["seed"] = b["seed"]
            g["10"]["inputs"]["filename_prefix"] = f"bandit5_{b['id']}_mask"; g["30"] = copy.deepcopy(RMBG); g["10"]["inputs"]["images"] = ["30", 0]
            run(g, masked)
        finally:
            src.unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001 - the other bandits keep going
        print(b["id"], "failed", type(e).__name__, getattr(e, "reason", ""), flush=True)
ref = INP / "bandit_mask_only_ref.png"; shutil.copyfile(B / "mask_only_ref.png", ref)
try:
    todo = [(i, f) for i, f in enumerate(sorted(B.glob("bandit_*.json"))) if not sys.argv[2:] or f.stem in sys.argv[2:]]
    with ThreadPoolExecutor(len(todo) or 1) as ex:                   # all at once: gpu_mgmt spreads them
        list(ex.map(lambda a: one(a[0], a[1], ref), todo))
finally:
    ref.unlink(missing_ok=True)
print("DONE", flush=True)
