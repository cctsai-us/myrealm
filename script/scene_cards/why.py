"""Diagnose: send one tiny txt2img (new_maid, 64 px, 1 step) and print gpu_mgmt's reason + error text (no secrets in it)."""
import copy, json, sys
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt
g = copy.deepcopy(json.loads(open("/home/cctsai/dev/myrealm/backend/data/templates/render/new_maid.json").read())["graph"])
for n in g.values(): n.pop("_note", None)
g["7"]["inputs"]["width"] = g["7"]["inputs"]["height"] = 256; g["8"]["inputs"]["steps"] = 1
try:
    gpu_mgmt.run("comfyui_image", {"workflow": g}, 600); print("ok")
except gpu_mgmt.GpuUnavailable as e:
    print(e.reason, str(e)[:300])
