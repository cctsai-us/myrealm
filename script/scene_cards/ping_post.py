"""Is POST /jobs answering? Send one tiny comfyui_image job (64x64 empty latent decode) and time the POST only."""
import os, time, httpx
g = {"1": {"class_type": "EmptyImage", "inputs": {"width": 64, "height": 64, "batch_size": 1, "color": 0}},
     "2": {"class_type": "SaveImage", "inputs": {"images": ["1", 0], "filename_prefix": "ping"}}}
t = time.time()
try:
    r = httpx.post(os.environ["GPU_MGMT_URL"].rstrip("/") + "/jobs", json={"kind": "comfyui_image", "input": {"workflow": g}}, headers={"X-Api-Key": os.environ["GPU_MGMT_KEY"]}, timeout=90)
    print("POST", r.status_code, f"{time.time() - t:.1f}s")
except Exception as e:
    print("POST failed", type(e).__name__, f"{time.time() - t:.1f}s")
