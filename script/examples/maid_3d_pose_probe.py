"""3D-controlled maid pose probe (owner 11-29 'use the 3d model in maid gen'): the maid's own Anima prompt (her approved
picture's record: pass_prompt) drawn again with battle_pose.json (Anima + mymaid25d + Anima pose control), the skeleton
detected by AnimaPoseControl from a 3D render (rift_3d_render.py of the rigged maid glb, any angle / frame).
Nothing registered. Run from the repo root:
  /usr/bin/python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/maid_3d_pose_probe.py \
     <her approved png> <3D render png> <out dir> <strength,strength,..> [seed]"""
import base64, copy, io, json, os, random, sys                       # job body, template
from pathlib import Path                                             # files

import httpx                                                         # admin API (negative)
from PIL import Image                                                # 3D render on white

sys.path.insert(0, "backend")                                        # reuse the project's gpu_mgmt client
from provider import gpu_mgmt                                        # noqa: E402  the only way to the GPUs

src, render, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
strengths = [float(s) for s in sys.argv[4].split(",")]               # pose control strengths to try
seed = int(sys.argv[5]) if len(sys.argv) > 5 else random.randint(1, 2**31 - 1)   # same seed for every strength
TPL = json.loads(Path("backend/data/templates/render/battle_pose.json").read_text(encoding="utf-8"))   # graph + card
rec = json.loads(src.with_suffix(".json").read_text(encoding="utf-8"))   # her picture's record (worker writes it)
prompt = rec.get("pass_prompt") or rec["prompt"]                     # her Anima words: looks + outfit
neg = httpx.get("http://localhost:4800/api/v1/admin/settings/new_maid_negative",
                headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15).json()["value"]   # the usual negative
im = Image.open(render).convert("RGBA")                              # the 3D render
buf = io.BytesIO()
Image.alpha_composite(Image.new("RGBA", im.size, "#FFFFFF"), im).convert("RGB").save(buf, "PNG")   # on white for detection
name = f"p3d_{render.stem}.png"                                      # sent with the job
out.mkdir(parents=True, exist_ok=True)
for s in strengths:
    g = copy.deepcopy(TPL["graph"])                                  # fresh graph per job
    for n in g.values():
        n.pop("_note", None)                                         # ComfyUI rejects unknown keys
    tag = f"m3d_{src.parent.name[-6:]}_{render.stem}_{seed}_s{s}"     # traceable names
    g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = prompt, neg
    g["8"]["inputs"]["seed"], g["16"]["inputs"]["strength"] = seed, s
    g["11"]["inputs"]["strength_model"] = s                          # the pose LoRA with the control (template keeps it 0)
    g["12"]["inputs"]["image"] = name                                # the 3D render
    g["10"]["inputs"]["filename_prefix"], g["18"]["inputs"]["filename_prefix"] = tag, f"{tag}_skeleton"
    o = gpu_mgmt.run(TPL["kind"], {"workflow": g, "images": {name: base64.b64encode(buf.getvalue()).decode()}}, 900,
                     gpu_id=TPL["gpu_id"])                           # the card with the pose nodes
    for f in o.get("files") or []:                                   # picture + skeleton
        (out / f["filename"]).write_bytes(gpu_mgmt.fetch(f["url"]))
        print(out / f["filename"], flush=True)
