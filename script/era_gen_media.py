"""Step 3 of doc/era_flow.md (maids): one normal and one battle_suit picture for every regular maid and figure maid of an
era.json made by era_gen_values.py. Prompt = settings new_maid_prompt / new_maid_negative (+ the era's race.negative);
words = the en of the options she drew; graph = templates/render/new_maid.json (Anima + our LoRA); GPU only via gpu_mgmt.
Anima jobs alternate the two Anima cards (ai-02/2, ai-01/3 — gpu-card-pinning). Pictures are saved to <out dir>; upload
to S3 and the media urls are a separate step. Nothing about any era is written here.
python script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/era_gen_media.py <era.json> <out dir> [base_url]"""
import base64
import concurrent.futures as cf
import copy
import json
import os
import random
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))                            # provider.gpu_mgmt: the only way to the GPUs
from provider import gpu_mgmt                                        # noqa: E402

ERA, OUT = Path(sys.argv[1]), Path(sys.argv[2])                      # input era.json, picture folder
BASE = (sys.argv[3] if len(sys.argv) > 3 else "http://localhost:4800").rstrip("/") + "/api/v1/admin"
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}
CARDS = ("ai-02/2", "ai-02/3", "ai-01/3")                            # Anima cards (0050tech 11-27: ai-02/3 takes anima too)
POSE = json.loads((ROOT / "backend" / "data" / "templates" / "maid" / "personas.json").read_text(encoding="utf-8"))["shared"]["pose"]["en"]   # approved pose
RMBG = json.loads((ROOT / "backend" / "data" / "templates" / "render" / "style_25d.json").read_text(encoding="utf-8"))["rmbg"]   # approved cut-out node
GRAPH = json.loads((ROOT / "backend" / "data" / "templates" / "render" / "new_maid.json").read_text(encoding="utf-8"))["graph"]




def figure_front(f: dict) -> str:
    """The figure's own age + face words (from design.prompt) and her/his height and weight (design), weighted first."""
    import re
    segs = (f.get("design") or {}).get("prompt", "").split(", ")
    age = next((s for s in segs if re.search(r"\\b\\d+s?\\b|aged|in (his|her)|around|about|elderly|young", s)), "")
    face = next((s for s in segs if "face" in s), "")
    build = next((s for s in segs if "build" in s), "")
    d = f.get("design") or {}
    body = ", ".join(x for x in (f"{d['height_cm']} cm tall" if d.get("height_cm") else "", f"{d['weight_kg']} kg" if d.get("weight_kg") else "") if x)
    parts = [x for x in (age, face, build) if x]
    out = f"({', '.join(parts)}:1.3)" if parts else ""
    return ", ".join(x for x in (out, f"({body}:1.2)" if body else "") if x)

def setting(key: str):
    r = httpx.get(f"{BASE}/settings/{key}", headers=H, timeout=15)
    if r.status_code != 200:
        sys.exit(f"設定 {key} 不存在（{r.status_code}）")
    return r.json()["value"]


def words(look: dict, pool: dict) -> str:
    """Her look ids -> the pool's prompt words, in the pool's key order; empty words skipped."""
    en = {}
    for key, opts in pool.items():
        o = next((x for x in opts if x["id"] == look.get(key)), None)   # her option
        if o and o.get("en"):
            en[key] = o["en"].replace("{age}", str(random.randint(*o["years"]))) if "{age}" in o["en"] and o.get("years") else o["en"]   # rift age range
    hair = ("hair_length", "hair_texture", "hair_color", "hair_style")   # one phrase, as gen_personas.hair_phrase
    if all(k in en for k in hair):                                   # "<length> <texture> <color> hair <style>"
        phrase = f"{en['hair_length']} {en['hair_texture']} {en['hair_color']} hair {en['hair_style']}"
        en = {**{k: v for k, v in en.items() if k not in hair}, "hair": phrase}
    return ", ".join(en.values())


def wear(outfit: dict) -> str:
    """Her drawn outfit -> one sentence (slot order as stored)."""
    return ", ".join(v for v in (outfit.get("slots") or {}).values() if v)


def graph(prompt: str, negative: str, seed: int, prefix: str) -> dict:
    g = copy.deepcopy(GRAPH)
    for n in g.values():
        n.pop("_note", None)                                         # notes are not for ComfyUI
    g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = prompt, negative
    g["8"]["inputs"]["seed"] = seed                                  # KSampler
    g["10"]["inputs"]["filename_prefix"] = prefix
    g["30"] = {"class_type": RMBG["class_type"], "inputs": {**RMBG["inputs"], "image": ["9", 0]}}   # owner 11-27: always transparent
    g["10"]["inputs"]["images"] = ["30", 0]                          # save the cut-out (RGBA)
    return g


era = json.loads(ERA.read_text(encoding="utf-8"))
U = era["universe"]
tpl, neg = setting("new_maid_prompt"), setting("new_maid_negative")
CAMERA = tpl.split("fixed camera", 1)[1].split(", 1girl", 1)[0].replace(" her ", " the ") if "fixed camera" in tpl else ""   # the setting's own camera words
CAMERA = ("fixed camera" + CAMERA) if CAMERA else ""
neg = ", ".join(x for x in (neg, U["race"].get("negative")) if x)    # + this era's race negative
pool = U["maid"]["traits_pool"]["look"]
todo = []                                                            # (file name, prompt, seed)
for m in U["maid"]["list"]:
    seed = random.SystemRandom().randint(1, 2**31 - 1)              # same seed for both pictures: same face
    for kind in ("normal", "battle_suit"):
        todo.append((f"maid_{m['id']}_{kind}.png", tpl.format(look=words(m["traits"]["look"], pool), uniform=wear(m["traits"][kind])), seed))
for f in U["figure"]:
    if "maid" not in f:
        continue
    t = f["maid"]["traits"]; age = (f["maid"].get("age") or {}).get("en")
    seed = random.SystemRandom().randint(1, 2**31 - 1)
    for kind in ("normal", "battle_suit"):
        look = ", ".join(x for x in (figure_front(f), age, words(t["look"], pool)) if x)
        todo.append((f"figure_{f['id']}_{kind}.png", tpl.format(look=look, uniform=wear(t[kind])), seed))
for f in U["figure"]:                                                # figures who are not maids: their own design prompt
    p = (f.get("design") or {}).get("prompt")
    if "maid" not in f and p:
        todo.append((f"person_{f['id']}.png", "mymaid25d, " + CAMERA + ", " + figure_front(f) + ", " + p.replace("transparent background", "").replace("slight three-quarter view", "") + ", " + POSE.replace(" her ", " the "), random.SystemRandom().randint(1, 2**31 - 1)))
RIFT_TPL = json.loads((ROOT / "backend" / "data" / "figures" / "rift" / "templates" / "traits.json").read_text(encoding="utf-8"))["person"]
rpool = U["rift"]["traits_pool"]
rlook = {**RIFT_TPL, **rpool.get("look", {})}                        # template keys + this era's own keys
rslots = rpool["normal"][0]["slots"] if rpool.get("normal") else {}
for i, r in enumerate(U["rift"].get("list", [])):                    # rift prompt as the approved bandit prompt_person
    t = r["traits"]; sex = "1man, male, adult man" if t["look"].get("gender") == "male" else "1girl"
    wear_r = ", ".join(next((o["en"] for o in rslots.get(s, []) if o["id"] == v), "") for s, v in t["normal"].get("slots", {}).items())
    p = f"mymaid25d, {sex}, solo, {words(t['look'], rlook)}, {wear_r}, modest fully covered, " + POSE.replace(" her ", " the ")
    todo.append((f"rift_{i + 1:02d}_{r['site']}_{r['event_no']}_normal.png", p, random.SystemRandom().randint(1, 2**31 - 1)))
ONLY = sys.argv[4] if len(sys.argv) > 4 else None                   # e.g. "figure": only files starting with it
if ONLY:
    todo = [t for t in todo if any(t[0].startswith(o + "_") or t[0] == o + ".png" for o in ONLY.split(","))]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "prompts.json").write_text(json.dumps([{"file": a, "prompt": b, "seed": c} for a, b, c in todo], ensure_ascii=False, indent=1))


def one(i_item):
    i, (name, prompt, seed) = i_item
    if (OUT / name).exists():
        return name, "exists"                                        # keep every picture; never redo silently
    try:
        out = gpu_mgmt.run("comfyui_anima", {"workflow": graph(prompt, neg, seed, name[:-4]), "images": {}}, 3600,
                           gpu_id=CARDS[i % len(CARDS)])                      # alternate the two Anima cards
        f = (out.get("files") or [{}])[0]
        (OUT / name).write_bytes(gpu_mgmt.fetch(f["url"]))
        return name, "ok"
    except Exception as e:                                           # type only
        return name, f"失敗 {type(e).__name__}"


with cf.ThreadPoolExecutor(max_workers=6) as ex:                     # keep both cards fed
    for name, st in ex.map(one, enumerate(todo)):
        print(name, st, flush=True)
