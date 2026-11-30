"""Diagnose the demo failure: send one weapon job alone and print gpu_mgmt's reason and message (no secrets in them)."""
import importlib.util, sys, time
sys.argv = ["x", "/media/cctsai/ai-data-02/cctsai/myrealm/fight_test", "/tmp", "/media/cctsai/ai-data-02/cctsai/myrealm/gen_demo"]
spec = importlib.util.spec_from_file_location("demo", sys.argv[0])
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt
src = open("/home/cctsai/dev/myrealm/script/scene_cards/gen_demo.py").read()
ns = {}; exec(src.split("def flat(p):")[0], ns)                       # the zturbo() graph only
t = time.time()
try:
    out = gpu_mgmt.run("comfyui_image", {"workflow": ns["zturbo"]("a Japanese naginata polearm, " + ns["STYLE"], 7, "demo_one")}, 600)
    print("ok", round(time.time() - t), "s", len(out["files"]))
except gpu_mgmt.GpuUnavailable as e:
    print(e.reason, str(e)[:300], "cause:", type(e.__cause__).__name__)
