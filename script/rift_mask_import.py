"""Meshy 11-28 step 2: each 3D mask, when imported, gets its back eye-bridge at (0,0,0), facing +Z. Done once per file;
the fitting code then loads the result as is. Eye-bridge from the mesh box (Meshy fix 3): x = the middle, y = 55-60 % of
the height (middle 57.5 % in rift_mask_insert.json meshy_fit), z = the back. No eye holes are measured (Meshy).
python rift_mask_import.py <out dir> <mask.glb> ..."""
import json                                                          # settings
import sys                                                           # arguments
from pathlib import Path                                             # paths

import trimesh                                                       # 3D files

ROOT = Path(__file__).resolve().parents[1]                           # repo root
F = json.loads((ROOT / "backend/data/templates/render/rift_mask_insert.json").read_text(encoding="utf-8"))["meshy_fit"]
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)      # where normalized files go

for src in sys.argv[2:]:                                             # each Meshy .glb
    mesh = trimesh.load(src, force="mesh")                           # one textured mesh; facing +Z (Meshy)
    lo, hi = mesh.bounds                                             # its box
    socket = [(lo[0] + hi[0]) / 2,                                   # x: the middle (Meshy: X = 0)
              lo[1] + (hi[1] - lo[1]) * F["eye_height_ratio"],       # y: eye height, 57.5 % from the bottom (Meshy)
              lo[2]]                                                 # z: the back of the mask (Meshy: 背部)
    mesh.apply_translation([-v for v in socket])                     # back eye-bridge -> (0,0,0)
    dst = OUT / Path(src).name                                       # same name, normalized folder
    mesh.export(dst)                                                 # .glb with its texture
    print(Path(src).name, "socket", [round(v, 4) for v in socket], "->", dst)
