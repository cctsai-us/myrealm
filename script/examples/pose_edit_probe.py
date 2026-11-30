"""Pose probe (CC 2026-11-27, 'hack it until you prove it works'): one maid's newest approved picture -> Qwen-Image-Edit
new pose -> 2.5D pass, through the worker's own run_one() (registered as a pending asset; nothing approved or deleted).
    /usr/bin/python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/pose_edit_probe.py <maid_id> <pose key>
Texts: backend/data/templates/render/pose_edit_probe.json; her looks: her picture's prompt; negative: setting new_maid_negative."""
import base64, json, os, random, sys                                 # template, env, images
from pathlib import Path                                             # files

import httpx                                                         # dev admin API (read only)
from uuid_utils.compat import uuid7                                  # job id, as the API makes them

sys.path.insert(0, "backend")                                        # reuse the worker
from worker import render                                            # run_one(): edit + 2.5D pass + register
from provider import gpu_mgmt                                        # free mode: same calls as run_one, no register

OUT = Path("/media/cctsai/ai-data-02/cctsai/myrealm_probes/pose")    # free mode results (big disk)


def free(a: dict, key: str, neg: str) -> None:
    """Any approved picture (its maid may be gone): edit + 2.5D pass exactly as run_one, saved to OUT, not registered."""
    pose, sw = TPL["poses"][key], TPL["swap"]                        # pose text, framing swap
    styled = bool(TPL.get("style_ref"))                              # 2.5D anchor head crop as image 2 (owner recipe 2026-11-22)
    lc = TPL["look_cut"]                                             # her looks = her picture's prompt between these
    look = a["prompt"].split(lc["after"], 1)[-1].split(lc["before"], 1)[0]   # hair, eyes, accessories, outfit
    job = {"id": a["id"], "prompt": TPL["edit_styled" if styled else "edit"].format(pose=pose, look=look), "pass_negative": neg,
           "pass_prompt": a["prompt"].replace(sw["from"], sw["to"].format(pose=pose))}   # as main()
    src, seed = f"pose_src_{a['id']}.png", random.randint(1, 2**31 - 1)   # sent picture name, edit seed
    ref = "pose_style_ref.png" if styled else None                   # image 2: style only
    g = render.outfit_graph(job, ref, src) if ref else render.outfit_graph(job, src, None)   # styled: image 1 = style, image 2 = her (2026-11-22 recipe)
    g["8"]["inputs"]["seed"], g["10"]["inputs"]["filename_prefix"] = seed, f"pose_{a['id']}"
    img = {src: base64.b64encode(Path(a["path"]).read_bytes()).decode()}   # her approved picture
    if ref:                                                          # + the style anchor
        img[ref] = base64.b64encode(Path(TPL["style_ref"]).read_bytes()).decode()
    out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": img}, render.WAIT_S, gpu_id="ai-02/0")   # as run_one
    edit_png = gpu_mgmt.fetch(out["files"][0]["url"])                # the edit result
    st = json.loads((render.TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # 2.5D recipe
    en = f"pose_{a['id']}_edit.png"                                  # sent to the pass
    sg = render.style_graph(job, en, seed + 1, st)                   # the worker's 2.5D graph
    sg["10"]["inputs"]["filename_prefix"] = f"pose_{a['id']}_25d"
    out = gpu_mgmt.run(st["kind"], {"workflow": sg, "images": {en: base64.b64encode(edit_png).decode()}}, render.WAIT_S,
                       gpu_id=st["gpu_id"])                          # Anima card
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a['id']}_{key}_{seed}{'_styled' if styled else ''}_edit.png").write_bytes(edit_png)   # both steps kept
    (OUT / f"{a['id']}_{key}_{seed}{'_styled' if styled else ''}_25d.png").write_bytes(gpu_mgmt.fetch(out["files"][0]["url"]))
    print(OUT / f"{a['id']}_{key}_{seed}{'_styled' if styled else ''}_25d.png", flush=True)       # path only

TPL = json.loads(Path("backend/data/templates/render/pose_edit_probe.json").read_text(encoding="utf-8"))   # the texts
ADMIN = "https://mymaid-admin-dev1.yoii.ai/api/v1/admin"            # the real dev domain


def main(maid_id: str, key: str) -> None:
    h = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
    c = httpx.Client(base_url=ADMIN, headers=h, timeout=60)          # read-only calls
    a = sorted([x for x in c.get("/assets", params={"maid_id": maid_id}).json() if x["status"] == "approved"],
               key=lambda x: x["created_at"])[-1]                    # her newest approved picture
    pose = TPL["poses"][key]                                         # the pose text
    sw = TPL["swap"]                                                 # framing words -> the pose
    if sw["from"] not in a["prompt"]:                                # never guess
        sys.exit(f"prompt has no '{sw['from']}'")
    neg = c.get("/settings/new_maid_negative").json()["value"]       # as her picture
    job = {"id": str(uuid7()), "kind": "outfit", "maid_id": maid_id, "src": a["path"], "ref": None,
           "prompt": TPL["edit"].format(pose=pose),                  # the edit instruction
           "pass_prompt": a["prompt"].replace(sw["from"], sw["to"].format(pose=pose)),   # her looks + the pose
           "pass_negative": neg, "negative": neg}                    # 2.5D pass negative
    render.run_one(job)                                              # edit, 2.5D pass, file + .json, pending asset
    print("done", job["id"], flush=True)                             # the job id (file: maids/<maid_id>/outfit_<id>.png)


if __name__ == "__main__":
    if sys.argv[1] == "--asset":                                     # free mode: an approved asset id
        hh = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
        cc = httpx.Client(base_url=ADMIN, headers=hh, timeout=60)
        aa = next(x for x in cc.get("/assets", params={"status": "approved", "limit": 500}).json() if x["id"] == sys.argv[2])
        free(aa, sys.argv[3], cc.get("/settings/new_maid_negative").json()["value"])
    else:
        main(sys.argv[1], sys.argv[2])                               # maid id, pose key
