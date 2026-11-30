"""2.5D pass for masked rifts (owner 11-28): era_25d.py's graph (new_maid.json + style_25d.json: Anima + mymaid25d img2img, RMBG),
plus head_keep (pose_edit_probe.json, owner 11-27: FaceSegment, repaint all but the head -> the mask is never repainted) and the
rift_mask_insert.json "draw" words (drop "eyes clearly visible...", add "(wearing a {mask}:1.5)", negative_add).
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_3d_25d.py <dir with prompts.json> <level> <denoise> [scp target]"""
import base64, copy, json, os, random, subprocess, sys
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs

SRC, LEVEL, DEN = Path(sys.argv[1]), (None if sys.argv[2] == "-" else int(sys.argv[2])), float(sys.argv[3])   # level "-": no mask (maids, owner 11-29)
SEND = sys.argv[4] if len(sys.argv) > 4 else None
OUT = SRC.parent / f"{SRC.name}_25dkeep_d{DEN}"; OUT.mkdir(exist_ok=True)
TPL = ROOT / "backend/data/templates/render"
ST = json.loads((TPL / "style_25d.json").read_text())                                 # rmbg, negative_extra
GRAPH = json.loads((TPL / "new_maid.json").read_text())["graph"]                      # Anima + our LoRA
HK = json.loads((TPL / "pose_edit_probe.json").read_text())["head_keep"]              # keep the head
DRAW = json.loads((TPL / "rift_mask_insert.json").read_text())["draw"]                # mask words
MASK = {m["level"]: m for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text())["rift_masks"]}[LEVEL]["prompt"] if LEVEL else None
r = httpx.get("http://localhost:4800/api/v1/admin/settings/new_maid_negative", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
NEG = f"{r.json()['value']}, {ST['negative_extra']}{DRAW['negative_add'] if MASK else ''}"           # setting + style extra + not a cloth mask

for row in json.loads((SRC / "prompts.json").read_text()):
    f = SRC / row["file"]
    if not f.exists():
        continue
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)
    g["5"]["inputs"]["text"] = row["prompt"].replace(DRAW["drop"], "") + DRAW["add"].format(mask=MASK) if MASK else row["prompt"]   # his words + the mask; maids: her own words
    g["6"]["inputs"]["text"] = NEG
    del g["7"]                                                                        # start from the picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f.name}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["40"] = {"class_type": HK["class_type"], "inputs": {**HK["inputs"], "images": ["20", 0]}}   # all but the head
    g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 1]}}
    g["8"]["inputs"].update(latent_image=["41", 0], denoise=DEN, seed=random.randint(1, 2**31 - 1))
    g["30"] = {"class_type": ST["rmbg"]["class_type"], "inputs": {**ST["rmbg"]["inputs"], "image": ["9", 0]}}   # cut-out
    g["10"]["inputs"].update(images=["30", 0], filename_prefix="25dk_" + f.stem)
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f.name: base64.b64encode(f.read_bytes()).decode()}}, 3600,
                     gpu_id="ai-02/3")                                                # Anima + FaceSegment: ai-02 only (era_pose_probe.py)
    (OUT / f.name).write_bytes(gpu_mgmt.fetch(o["files"][0]["url"])); print("job", o["job_id"], f.name, flush=True)
    if SEND:
        subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(OUT / f.name), f"{SEND}25dk_d{DEN}_{f.name}"], check=False)
