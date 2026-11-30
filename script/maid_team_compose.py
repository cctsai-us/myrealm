"""4 approved maids -> one team picture (owner 11-29, doc/proposal_maid_team_4.md, test first).
Step 3: paste the cut-outs by a layout (no AI, faces unchanged). Step 5: one light 2.5D pass (new_maid.json Anima + LoRA img2img)
with head_keep (pose_edit_probe.json FaceSegment: every face kept). Prompt = the LoRA trigger word, read from the maids' own
embedded prompts (first word), nothing written here.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/maid_team_compose.py \
  <layout json> <layout code> <out dir> <denoise,denoise,..> <maid png> x4 [scp target]"""
import base64, copy, json, os, random, subprocess, sys
from pathlib import Path
import httpx
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                                         # noqa: E402  the only way to the GPUs

lay_file, code, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
dens = [float(d) for d in sys.argv[4].split(",")]                                     # 2.5D strengths to try
maids = [Path(p) for p in sys.argv[5:9]]                                               # slot order = layout order
send = sys.argv[9] if len(sys.argv) > 9 else None
out.mkdir(parents=True, exist_ok=True)
L = next(l for l in json.loads(Path(lay_file).read_text())["team_layouts"] if l["code"] == code)
W, H = L["width"], L["height"]

from helper.team_compose import paste                                                 # noqa: E402  the same paste as the worker
comp = out / f"{code}_composite.png"
comp.write_bytes(paste([m.read_bytes() for m in maids], L)); print("composite", comp, flush=True)
if send:
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(comp), send], check=False)

TPL = ROOT / "backend/data/templates/render"
ST = json.loads((TPL / "style_25d.json").read_text())                                 # negative_extra
GRAPH = json.loads((TPL / "new_maid.json").read_text())["graph"]                      # Anima + our LoRA
HK = json.loads((TPL / "pose_edit_probe.json").read_text())["head_keep"]              # keep the heads
trig = {json.loads(Image.open(m).info["prompt"])["5"]["inputs"]["text"].split(",")[0] for m in maids}   # the LoRA trigger word
r = httpx.get("http://localhost:4800/api/v1/admin/settings/new_maid_negative", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
neg = f"{r.json()['value']}, {ST['negative_extra']}"                                  # setting + style extra
for den in dens:
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)
    g["5"]["inputs"]["text"] = ", ".join(sorted(trig))
    g["6"]["inputs"]["text"] = neg
    del g["7"]                                                                        # start from the composite
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": comp.name}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["40"] = {"class_type": HK["class_type"], "inputs": {**HK["inputs"], "images": ["20", 0]}}   # all but the heads
    g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 1]}}
    g["8"]["inputs"].update(latent_image=["41", 0], denoise=den, seed=random.randint(1, 2**31 - 1))
    g["10"]["inputs"].update(filename_prefix=f"team_{code}_d{den}")
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {comp.name: base64.b64encode(comp.read_bytes()).decode()}}, 3600,
                     gpu_id="ai-02/3")                                                # same card as rift_3d_25d.py
    p = out / f"{code}_25d_d{den}.png"
    p.write_bytes(gpu_mgmt.fetch(o["files"][0]["url"])); print("job", o["job_id"], p, flush=True)
    if send:
        subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(p), send], check=False)
