"""Owner 2026-11-26 "i like the old mask" + "keep the crack": redo the Blank Mask on bandit_01/02 with the Atago time
thief's mask as image 2 (old_mask_ref.png). Qwen-Image-Edit-2511 + RMBG-2.0 through gpu_mgmt. Args: bandits_dir ids..."""
import base64, copy, json, shutil, sys
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B = Path(sys.argv[1]); INP = Path.home() / "dev/ComfyUI/input"       # bandits folder, ComfyUI input
TPL = Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json")
PROMPT = ("Put the exact mask from image 2 on the person in image 1: the same angular white full-face mask with faceted cheeks, "
          "upward-slanted narrow eye slits with a faint blue glow, the thin gold crack from the forehead down through the right eye, "
          "and the thin mouth line. The mask covers the whole face, no facial features visible. Keep everything else in image 1 exactly "
          "the same: body, hair, headwear, clothes, pose, colours, white background and the art style.")
ref = INP / "bandit_old_mask_ref.png"; shutil.copyfile(B / "old_mask_ref.png", ref)
try:
    for bid in sys.argv[2:]:
        b = json.loads((B / f"{bid}.json").read_text()); src = INP / f"{bid}_src.png"; shutil.copyfile(B / f"{bid}_nomask.png", src)
        try:
            g = copy.deepcopy(json.loads(TPL.read_text())["graph"])
            for n in g.values(): n.pop("_note", None)
            g["21"]["inputs"]["image"] = src.name; g["22"]["inputs"]["image"] = ref.name   # image 1 person, image 2 mask
            g["5"]["inputs"]["prompt"] = PROMPT; g["8"]["inputs"]["seed"] = b["seed"]; g["10"]["inputs"]["filename_prefix"] = f"bandit_{bid}_mask2"
            g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0,
                       "mask_offset": 0, "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
            g["10"]["inputs"]["images"] = ["30", 0]
            out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 1800)
            (B / f"{bid}_blank_mask.png").write_bytes(base64.b64decode(out["files"][0]["b64"])); print(bid, "remask ok", flush=True)
        except Exception as e:  # noqa: BLE001
            print(bid, "remask failed", type(e).__name__, flush=True)
        finally:
            src.unlink(missing_ok=True)
finally:
    ref.unlink(missing_ok=True)
print("REMASK DONE", flush=True)
