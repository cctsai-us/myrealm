"""Pose reference pictures for AnyPose (owner 11-27, vs.webp): Z-Image-Turbo, one plain full-body woman per pose,
texts from pose_edit_probe.json "pose_ref". References only, never shown to players.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/pose_ref_gen.py <out dir> <n per pose>"""
import json, random, sys                                             # texts, seeds, args
from pathlib import Path                                             # files

ROOT = Path(__file__).resolve().parents[2]                           # repo root
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "script" / "examples"))
from provider import gpu_mgmt                                        # noqa: E402  the only way to the GPUs
from maid_candidates import workflow                                 # noqa: E402  the existing Z-Image-Turbo graph

REF = json.loads((ROOT / "backend/data/templates/render/pose_edit_probe.json").read_text(encoding="utf-8"))["pose_ref"]
OUT, N = Path(sys.argv[1]), int(sys.argv[2])                         # output folder, pictures per pose
OUT.mkdir(parents=True, exist_ok=True)                               # folder
for key, text in REF.items():                                        # each pose
    for i in range(N):                                               # a few to choose from
        seed = random.randint(1, 2**31 - 1)                          # new seed each
        out = gpu_mgmt.run("comfyui_image", {"workflow": workflow(text, f"poseref_{key}", seed, 832, 1216)}, 600)   # unpinned (0050tech)
        p = OUT / f"pose_ref_{key}_{seed}.png"                       # never over a file
        p.write_bytes(gpu_mgmt.fetch(out["files"][0]["url"]))        # saved
        print(p, flush=True)                                         # path only
