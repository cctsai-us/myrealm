"""Cancel only QUEUED gpu_mgmt jobs whose ids appear in the given log files (never running ones). Key read in-process, never on argv."""
import re, sys, httpx
K = open("/home/cctsai/dev/gpu_mgmt/var/comfyui_client.key").read().strip(); H = {"X-Api-Key": K}; B = "http://127.0.0.1:8620/jobs/"
ids = sorted({m for f in sys.argv[1:] for m in re.findall(r"job ([0-9a-f-]{36})", open(f).read())})
c = 0
for j in ids:
    try:
        if httpx.get(B + j, headers=H, timeout=10).json().get("status") == "queued":
            c += httpx.delete(B + j, headers=H, timeout=10).status_code == 200
    except Exception as e:  # noqa: BLE001
        print(j, type(e).__name__)
print("checked", len(ids), "cancelled", c)
