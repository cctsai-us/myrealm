"""Battle pose probe (CC 2026-11-27): one maid, same seed, pose control on / off (strengths of battle_pose.json).
Run from the repo root (keys loaded by env_run, never printed):
    /usr/bin/python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/battle_pose_probe.py <maid_id>
Her prompt = her newest picture's prompt (dev admin API) with the template's swap; negative = setting new_maid_negative.
Pictures go to OUT; nothing is registered, approved or rejected."""
import base64, copy, io, json, os, random, sys                       # job body, template, crop in memory
from pathlib import Path                                             # files

import httpx                                                         # dev admin API
from PIL import Image                                                # crop the reference picture

sys.path.insert(0, "backend")                                        # reuse the project's gpu_mgmt client
from provider import gpu_mgmt                                        # run() / fetch(), as worker/render.py

TPL = json.loads(Path("backend/data/templates/render/battle_pose.json").read_text(encoding="utf-8"))   # all knobs live here
OUT = Path("/media/cctsai/ai-data-02/cctsai/myrealm_probes/battle_pose")   # big disk, never the home NVMe
ADMIN = "https://mymaid-admin-dev1.yoii.ai/api/v1/admin"            # the real dev domain


def admin() -> httpx.Client:                                         # Cloudflare Access service token from env
    h = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
    return httpx.Client(base_url=ADMIN, headers=h, timeout=60)


def main(maid_id: str) -> None:
    c = admin()                                                      # read-only calls
    a = sorted(c.get("/assets", params={"maid_id": maid_id}).json(), key=lambda x: x["created_at"])[-1]   # her newest picture
    sw = TPL["swap"]                                                 # framing words -> pose words
    if sw["from"] not in a["prompt"]:                                # never guess where the pose goes
        sys.exit(f"prompt has no '{sw['from']}'")
    prompt = a["prompt"].replace(sw["from"], sw["to"])               # her looks and clothes unchanged
    neg = c.get("/settings/new_maid_negative").json()["value"]       # the same negative as her picture
    pr = TPL["pose_ref"]                                             # the reference picture and its crop box
    buf = io.BytesIO()                                               # crop in memory
    Image.open(pr["src"]).convert("RGB").crop(tuple(pr["crop"])).save(buf, "PNG")   # the left maid only
    images = {pr["name"]: base64.b64encode(buf.getvalue()).decode()}   # sent with the job (any card can read it)
    seed = random.randint(1, 2**31 - 1)                              # one seed for both: only the control differs
    OUT.mkdir(parents=True, exist_ok=True)                           # result folder
    for s in TPL["strengths"]:                                       # 1.0 = control, 0.0 = none
        g = copy.deepcopy(TPL["graph"])                              # fresh graph per job
        tag = f"bp_{maid_id[-6:]}_{seed}_s{s}"                       # traceable file names
        g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = prompt, neg
        g["8"]["inputs"]["seed"], g["16"]["inputs"]["strength"] = seed, s
        g["12"]["inputs"]["image"] = pr["name"]                      # the sent picture
        g["10"]["inputs"]["filename_prefix"], g["18"]["inputs"]["filename_prefix"] = tag, f"{tag}_skeleton"
        for n in g.values():                                         # ComfyUI rejects unknown keys
            n.pop("_note", None)
        out = gpu_mgmt.run(TPL["kind"], {"workflow": g, "images": images}, 900, gpu_id=TPL["gpu_id"])   # only ai-02/2 has the nodes
        for f in out.get("files") or []:                             # picture + skeleton
            (OUT / f["filename"]).write_bytes(gpu_mgmt.fetch(f["url"]))
            print(OUT / f["filename"], flush=True)                   # path only


if __name__ == "__main__":
    main(sys.argv[1])                                                # e.g. 凜 01a21e54-c87c-7700-bf77-8f05b897e009
