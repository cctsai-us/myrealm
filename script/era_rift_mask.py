"""Owner 11-27: a rift's battle_suit picture = the same person with the mask of his level on. Qwen-Image-Edit
(templates/render/outfit_edit.json, the approved edit graph; comfyui_edit on ai-02/0) with image 1 = his normal picture,
image 2 = mask_level_<level>.png; instruction = the approved bandit prompt_mask (figures/rift/bandits/bandit_01.json)
without its one-person face words. Then era_25d.py does the 2.5D pass + cut-out on the results.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/era_rift_mask.py <era.json> <normal dir> <mask dir> <out dir>"""
import base64
import concurrent.futures as cf
import copy
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                        # noqa: E402

ERA, NORMAL, MASKS, OUT = (Path(a) for a in sys.argv[1:5]); OUT.mkdir(parents=True, exist_ok=True)
GRAPH = json.loads((ROOT / "backend" / "data" / "templates" / "render" / "outfit_edit.json").read_text(encoding="utf-8"))["graph"]
SAY = json.loads((ROOT / "backend" / "data" / "figures" / "rift" / "bandits" / "bandit_01.json").read_text(encoding="utf-8"))["prompt_mask"]
SAY = re.sub(r"this person's own [^.]*? face exactly", "this person's own face exactly", SAY)   # any person, not bandit_01
RMBG_ONLY = len(sys.argv) > 5 and sys.argv[5] == "rmbg_only"          # input = 2.5D normals, output = cut-out only
RMBG = json.loads((ROOT / "backend" / "data" / "templates" / "render" / "style_25d.json").read_text(encoding="utf-8"))["rmbg"]
NORMAL_PROMPTS = {x["file"]: x["prompt"] for x in json.loads((NORMAL / "prompts.json").read_text(encoding="utf-8"))}
era = json.loads(ERA.read_text(encoding="utf-8"))
todo = []
for i, r in enumerate(era["universe"]["rift"]["list"]):
    base = f"rift_{i + 1:02d}_{r['site']}_{r['event_no']}"
    todo.append((NORMAL / f"{base}_normal.png", MASKS / f"mask_level_{r['level']}.png", f"{base}_battle_suit.png", base))
(OUT / "prompts.json").write_text(json.dumps(                       # for era_25d.py: his own words + the mask
    [{"file": t[2], "prompt": NORMAL_PROMPTS.get(t[0].name, "") + ", wearing a full-face mask"} for t in todo],
    ensure_ascii=False, indent=1), encoding="utf-8")


def one(t):
    src, mask, name, base = t
    if RMBG_ONLY and src.exists():                                   # a transparent 2.5D picture: put it on light grey for the edit
        from PIL import Image
        im = Image.open(src).convert("RGBA"); bg = Image.new("RGBA", im.size, (230, 230, 232, 255)); bg.alpha_composite(im)
        flat = OUT / ("_in_" + src.name); bg.convert("RGB").save(flat); src = flat
    if (OUT / name).exists():
        return name, "exists"
    if not src.exists():
        return name, "沒有便服圖"
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)
    g["21"]["inputs"]["image"], g["22"]["inputs"]["image"] = src.name, mask.name
    g["5"]["inputs"]["prompt"] = SAY
    g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1)               # KSampler seed (template has a placeholder)
    g["10"]["inputs"]["filename_prefix"] = "mask_" + base
    if RMBG_ONLY:                                                    # owner 11-27: rift masks skip the 2.5D pass
        g["30"] = {"class_type": RMBG["class_type"], "inputs": {**RMBG["inputs"], "image": ["9", 0]}}
        g["10"]["inputs"]["images"] = ["30", 0]                      # cut-out of the edit, no repaint
    try:
        out = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {src.name: base64.b64encode(src.read_bytes()).decode(),
                                                                       mask.name: base64.b64encode(mask.read_bytes()).decode()}},
                           3600, gpu_id="ai-02/0")                    # plain edits: ai-02/0 only
        print("job", out.get("job_id"), name, flush=True)
        (OUT / name).write_bytes(gpu_mgmt.fetch((out.get("files") or [{}])[0]["url"]))
        return name, "ok"
    except Exception as e:
        return name, f"失敗 {type(e).__name__} {getattr(e, 'reason', '')} {str(e)[:160]}"


with cf.ThreadPoolExecutor(max_workers=3) as ex:
    for name, st in ex.map(one, todo):
        print(name, st, flush=True)
