"""ONE-OFF (owner 11-29: delete after use). Exact prompts of the owner-picked finals, read from the gpu_mgmt jobs that made them:
final mac_sync/.../final/NN_*_s<S>*.png -> old logs naming S -> their job ids -> each job's output PNG carries its ComfyUI graph.
Anima job with seed S or S+1 -> prompt, negative, denoise; Qwen-Edit job with seed S -> edit. An event is written only when all
its pages resolve (scene_prompt.common -> "", negative = the pages' one negative). Dry run unless --apply."""
import argparse, io, json, os, re, sys                               # CLI, PNG bytes, graph, env, patterns, exit
from pathlib import Path                                             # paths
import httpx                                                         # admin API + gpu_mgmt job view
from PIL import Image                                                # PNG text chunk "prompt"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend")); from provider import gpu_mgmt   # file fetch
ap = argparse.ArgumentParser(); ap.add_argument("src_era"); ap.add_argument("logs")   # mac_sync era folder; old log folder
ap.add_argument("--era", required=True); ap.add_argument("--api", required=True); ap.add_argument("--apply", action="store_true")
a = ap.parse_args()
A = httpx.Client(base_url=a.api, timeout=120, headers={"X-Admin-Key": os.environ["ADMIN_KEY"],
    "CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]})   # admin API
G = httpx.Client(base_url=os.environ["GPU_MGMT_URL"].rstrip("/"), headers={"X-Api-Key": os.environ["GPU_MGMT_KEY"]}, timeout=60)   # read only
d = A.get(f"/eras/{a.era}/data").raise_for_status().json(); evs = {e["title"].get("zh_tw"): e for s in d["sites"] for e in s["events"]}
logs = {p: p.read_text(errors="ignore") for p in Path(a.logs).glob("*.log")}   # every old log
seen: dict[str, list] = {}                                           # job id -> [(seed, denoise, pos, neg, kind)]
def graphs(jid, kind):                                               # samplers of one job's first output PNG
    if jid not in seen:
        fs = (G.get(f"/jobs/{jid}").json().get("output") or {}).get("files") or []   # job view (no input there)
        g = json.loads(Image.open(io.BytesIO(gpu_mgmt.fetch(fs[0]["url"]))).info.get("prompt") or "null") if fs else None
        txt = lambda l: (g[l[0]]["inputs"].get("text") or g[l[0]]["inputs"].get("prompt") or "") if isinstance(l, list) else ""
        seen[jid] = [(n["inputs"]["seed"], n["inputs"].get("denoise"), txt(n["inputs"].get("positive")), txt(n["inputs"].get("negative")), kind)
                     for n in (g or {}).values() if n.get("class_type") == "KSampler"]   # one tuple per sampler
    return seen[jid]
for fin in sorted(Path(a.src_era).glob("sites/*/*/final")):          # 12 events with finals
    card = next(fin.parent.glob("*scene_cards*v0.02.md"), None) or next(fin.parent.glob("*scene_cards*.md"))   # owner: v0.02 when two
    ev = evs.get(re.search(r"：(.+?)的 3 張", card.read_text().splitlines()[0]).group(1)); rows = {}   # its event
    for f in sorted(fin.glob("*.png")):                              # NN_..._s<S>...png
        n, S = int(f.name[:2]), int(re.search(r"_s(\d+)", f.name).group(1))   # page, seed
        jobs = [(j, k) for t in logs.values() if re.search(rf"\b{S}\b|s{S}", t) for j, k in re.findall(r"job ([0-9a-f-]{36}) (\w+)", t)]
        hits = [x for j, k in dict.fromkeys(jobs) for x in graphs(j, k)]   # every sampler of those jobs
        an = {(x[2], x[3], x[1]) for x in hits if x[4] == "comfyui_anima" and x[0] in (S, S + 1)}   # Anima pass(es)
        ed = {x[2] for x in hits if x[4] == "comfyui_edit" and x[0] == S}   # Qwen-Edit instruction(s)
        rows[n] = (an.pop(), ed.pop() if len(ed) == 1 else "") if len(an) == 1 and len(ed) <= 1 else None   # unique or unresolved
        print(f"{fin.parent.name} p{n} s{S}: anima={len(an) + (rows[n] is not None)} edit={len(ed)}",
              "\n  prompt=" + repr(rows[n][0][0][:110]) + "\n  edit=" + repr(rows[n][1][:110]) + f"\n  denoise={rows[n][0][2]}" if rows[n] else "  停：無法確定")
    negs = {r[0][1] for r in rows.values() if r}                     # the pages' negatives
    if None in rows.values() or len(rows) != 3 or len(negs) != 1: print(f"停：{fin.parent.name} 不寫入（頁沒對到或負面提示詞不同）"); continue
    if not a.apply: continue                                         # dry run
    A.patch(f"/eras/{a.era}/nodes/{ev['id']}", json={"scene_prompt": {**ev["scene_prompt"], "common": "", "negative": negs.pop()}}).raise_for_status()
    for n, ((pos, _, den), edit) in rows.items():                    # each page
        A.patch(f"/eras/{a.era}/nodes/{ev['pages'][n - 1]['id']}", json={"scene": {**ev["pages"][n - 1]["scene"], "prompt": pos, "edit": edit, "denoise": den}}).raise_for_status()
    print(f"已寫入 {fin.parent.name}")
