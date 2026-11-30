"""Owner 2026-11-26: 3 rolled bandits (bandits/bandit_XX.json). Step 1 = the person without a mask, same way as the
100 maids (Anima merge + mymaid25d_anima_c_e3 @0.5, templates/render/new_maid.json), white background, front view.
Step 2 = Qwen-Image-Edit-2511 (templates/render/outfit_edit.json) puts on the mask of the bandit's level, RMBG-2.0 alpha.
All through gpu_mgmt. Args: bandits_dir."""
import base64, copy, json, shutil, sys
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B = Path(sys.argv[1]); TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render")
INP = Path.home() / "dev/ComfyUI/input"                              # LoadImage reads here (as worker/render.py)
OUTFIT = {"male": "disguised as a guest at a Sengoku period renga poetry gathering, dark grey suou robe and matching ankle-length hakama, black kosode underneath, black samurai eboshi hat, folding fan in the sash, white tabi socks and straw zori sandals",
          "female": "disguised as a guest at a Sengoku period renga poetry gathering, dark grey ankle-length kosode with a plain black obi, folding fan in the obi, white tabi socks and straw zori sandals"}
NEG = "lowres, bad anatomy, bad hands, text, watermark, worst quality, low quality, nsfw, maid, apron, multiple people, head out of frame, from above, high angle, from below, low angle, foreshortening, fisheye, leaning forward, dutch angle, side view, cropped feet, bare chest, mask, sword, armor, ninja"
SEX_NEG = {"male": "woman, girl, female", "female": "man, beard, mustache"}
RMBG = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
        "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
def tpl(name):
    g = copy.deepcopy(json.loads((TPL / f"{name}.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    return g
def run(g, path):
    out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 1800)
    path.write_bytes(base64.b64decode(out["files"][0]["b64"])); print(path.name, "ok", flush=True)
for i, f in enumerate(sorted(B.glob("bandit_*.json"))):
    b = json.loads(f.read_text()); p = b["person"]; sex = p["gender"]["id"]
    looks = ", ".join(p[k]["en"] for k in ("height", "figure", "face", "eye_shape", "eye_color", "brows", "skin", "hair_length", "hair_texture", "hair_color", "hair_style", "mole", "features") if p[k]["en"])
    b["prompt_person"] = (f"mymaid25d, 1{'man' if sex == 'male' else 'woman'}, solo, {b['region']['en']} {p['gender']['en']}, {p['age']['en']}, {looks}, {OUTFIT[sex]}, "
                          "full body, standing straight, front view, looking at viewer, eye-level shot, whole body from head to feet, both feet visible, white background, 2.5D semi-realistic anime illustration")
    b["prompt_mask"] = (f"Put a {b['level']['en']} on the person in image 1, covering the whole face completely, no facial features visible. "
                        "Keep everything else exactly the same: body, hair, headwear, clothes, pose, colours, white background and the art style.")
    b["seed"] = 20261126 + i; f.write_text(json.dumps(b, ensure_ascii=False, indent=2))
    plain = B / f"{b['id']}_nomask.png"; masked = B / f"{b['id']}_{b['level']['id']}_mask.png"
    try:
        g = tpl("new_maid"); g["5"]["inputs"]["text"] = b["prompt_person"]; g["6"]["inputs"]["text"] = f"{NEG}, {SEX_NEG[sex]}"
        g["8"]["inputs"]["seed"] = b["seed"]; g["10"]["inputs"]["filename_prefix"] = f"bandit_{b['id']}"
        run(g, plain)                                                # step 1: the person, white background
        src = INP / f"{b['id']}_src.png"; shutil.copyfile(plain, src)
        try:
            g = tpl("outfit_edit"); g["21"]["inputs"]["image"] = src.name; del g["22"]
            for n in ("5", "6"): g[n]["inputs"].pop("image2")
            g["5"]["inputs"]["prompt"] = b["prompt_mask"]; g["8"]["inputs"]["seed"] = b["seed"]
            g["10"]["inputs"]["filename_prefix"] = f"bandit_{b['id']}_mask"; g["30"] = copy.deepcopy(RMBG); g["10"]["inputs"]["images"] = ["30", 0]
            run(g, masked)                                           # step 2: the mask, transparent background
        finally:
            src.unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001 - keep going with the next bandit
        print(b["id"], "failed", type(e).__name__, flush=True)
print("DONE", flush=True)
