"""Owner 2026-11-26: bandit_01's mask was crooked, did not fit her face shape, and her bangs vanished. Redo the mask only:
image 1 = her unmasked picture, image 2 = the old mask; the mask follows her face outline, straight and centred, bangs kept.
Qwen-Image-Edit-2511 + RMBG-2.0 through gpu_mgmt. Args: bandits_dir bandit_id seed."""
import base64, copy, json, shutil, sys
from pathlib import Path
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
B, BID, SEED = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]); INP = Path.home() / "dev/ComfyUI/input"
b = json.loads((B / f"{BID}.json").read_text()); face = b["person"]["face"]["en"]
b["prompt_mask"] = (f"Put the white mask from image 2 on the woman in image 1. The mask is reshaped to fit her own {face} exactly: "
    "same width as her face, its outline follows her jaw and cheeks, perfectly straight and centred, level with her eyes, not tilted, not shifted. "
    "Her blunt bangs stay in front, falling over the top edge of the mask; her hair is unchanged. Keep from image 2: the angular white surface, "
    "narrow eye slits with a faint blue glow, the thin gold crack from the forehead down through the right eye, the thin mouth line. "
    "No facial features visible. Output the whole image 1 at the same size and framing: full body from head to feet, same position, do not zoom in or crop. Keep everything else in image 1 exactly the same: body, hair, clothes, items, pose, colours, white background, art style.")
src, ref = INP / f"{BID}_src_r.png", INP / "bandit_old_mask_ref_r.png"
shutil.copyfile(B / f"{BID}_nomask.png", src); shutil.copyfile(B / "old_mask_ref.png", ref)
try:
    g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    g["21"]["inputs"]["image"] = src.name; g["22"]["inputs"]["image"] = ref.name
    g["5"]["inputs"]["prompt"] = b["prompt_mask"]; g["8"]["inputs"]["seed"] = SEED; g["10"]["inputs"]["filename_prefix"] = f"bandit2_{BID}_remask"
    g["30"] = {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0, "mask_offset": 0,
               "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}}
    g["10"]["inputs"]["images"] = ["30", 0]
    out = gpu_mgmt.run("comfyui_image", {"workflow": g}, 1800)
    p = B / f"{BID}_{b['level']['id']}_mask_v3.png"; p.write_bytes(base64.b64decode(out["files"][0]["b64"]))
    (B / f"{BID}.json").write_text(json.dumps(b, ensure_ascii=False, indent=2)); print(p.name, "ok", flush=True)
except Exception as e:  # noqa: BLE001
    print(BID, "remask failed", type(e).__name__, flush=True)
finally:
    src.unlink(missing_ok=True); ref.unlink(missing_ok=True)
print("REMASK DONE", flush=True)
