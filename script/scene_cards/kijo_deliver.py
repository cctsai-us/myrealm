"""Deliver one passing sakamoto_kijo picture: optional lower-third darkening (doc: bottom third darker for text), cut left/center/right
1290x2796 into dlv/, scp to the event's output/. Args: run_dir page seed dark(0/1)"""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
R, no, seed, dark = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4] == "1"
full = Image.open(R / f"sakamoto_kijo_{no}_full_s{seed}.png").convert("RGB")
if dark:                                                              # rows from 60 % down: x1.0 -> x0.55
    a = np.asarray(full).astype(np.float32); H = a.shape[0]; y0 = int(H * 0.6)
    f = np.ones(H, np.float32); f[y0:] = np.linspace(1.0, 0.55, H - y0)
    full = Image.fromarray((a * f[:, None, None]).clip(0, 255).astype(np.uint8))
if no == "03":                                                       # owner: boathouses brighter so outlines read (gamma lift)
    a = np.asarray(full).astype(np.float32) / 255.0; full = Image.fromarray((np.power(a, 0.75) * 255).clip(0, 255).astype(np.uint8))
D = R / "dlv"; D.mkdir(exist_ok=True); W, H = full.size; w = round(H * 9 / 19.5); outs = []
for pos, x0 in (("left", 0), ("center", (W - w) // 2), ("right", W - w)):
    p = D / f"sakamoto_kijo_{no}_{pos}_s{seed}.png"; full.crop((x0, 0, x0 + w, H)).resize((1290, 2796), Image.LANCZOS).save(p); outs.append(str(p))
subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *outs, "ms:~/Downloads/my_realm/eras/honnoji_1582/sites/02_sakamoto/sakamoto_kijo/output/"], check=True)
print("sent", *[Path(o).name for o in outs])
