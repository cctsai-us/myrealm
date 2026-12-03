"""Owner 12-02: Gemma fills empty figure looks + everyday outfit (gpu_mgmt). Dry run unless --apply.
python script/env_run.py envs/.env.dev python -I script/figure_looks_gemma.py <era> [figure_id ...] [--from <answers.json>] [--apply]
--from: answers by figure id (e.g. from Meshy) instead of asking Gemma; same checks, same write."""
import json, os, re, sys                                             # parse answers, cm number, keys from env, args
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))   # use provider.gpu_mgmt
import httpx                                                         # admin API
from provider import gpu_mgmt                                        # the only way to the GPUs
LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # 4 languages always
h = {"X-Admin-Key": os.environ["ADMIN_KEY"], "CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}  # never printed, never in argv
c = httpx.Client(base_url=os.environ.get("ADMIN_API", "https://mymaid-admin-dev1.yoii.ai/api/v1/admin"), headers=h, timeout=120)
src = json.load(open(sys.argv[sys.argv.index("--from") + 1])) if "--from" in sys.argv else None   # answers by figure id
args = [x for i, x in enumerate(sys.argv[1:], 1) if x not in ("--apply", "--from") and sys.argv[i - 1] != "--from"]   # era, ids
era, only, apply = args[0], set(args[1:]), "--apply" in sys.argv     # era code, picked ids, write or not
cfg = c.get("/settings/figure_look_prompt").raise_for_status().json()["value"]   # {prompt, keys: {male, female}}: owner edits it
d = c.get(f"/eras/{era}/data").raise_for_status().json()             # era.json via the API
for f in d["universe"]["figure"]:                                    # every figure
    g, t = f.get("gender"), f.get("traits") or {}                    # male / female; its traits
    if (only and f["id"] not in only) or (t.get("look") or {}).get(g): continue   # picked ones; never overwrite a filled look
    q = cfg["prompt"].format(era=d["name"]["en"], name=f["name"]["en"], role=f["role"]["en"], gender=g, keys=", ".join(cfg["keys"][g]))
    out = src.get(f["id"]) if src is not None else None              # a file answer for this figure, if given
    if src is not None and out is None: continue                     # --from: only the figures in the file
    for tries in (1, 2) if out is None else ():                      # Gemma only when there is no file answer
        try:
            out = json.loads(gpu_mgmt.chat("gemma3_12b_chat", [{"role": "user", "content": q}], 300).strip("`\n").removeprefix("json"))
        except Exception as e:                                       # busy GPU, not JSON ...
            print(f"停：{f['id']} {type(e).__name__}"); out = {}; continue   # type only
        m = re.search(r"\d{3}", str(((out.get("look") or {}).get("height") or {}).get("en", "")))   # e.g. "about 185 cm" -> 185
        if m:
            out["look"]["height"] = {l: m.group() for l in LANGS}; break   # same plain number in all 4 languages
    out = out or {}                                                  # Gemma gave nothing
    lk, inner = out.get("look") or {}, out.get("inner") or {}        # look per key; everyday outfit
    bad = [k for k in cfg["keys"][g] if not all(str((lk.get(k) or {}).get(l) or "").strip() for l in LANGS)]   # missing words
    bad += ["inner"] if not all(str(inner.get(l) or "").strip() for l in LANGS) else []                     # missing outfit
    bad += [] if str((lk.get("height") or {}).get("en", "")).strip().isdigit() else ["height"]              # cm number
    print(f["id"], f["name"]["zh_tw"], f"缺 {bad}" if bad else "", json.dumps(out, ensure_ascii=False))          # what came back
    if bad or not apply: continue                                    # dry run / incomplete: nothing written
    t = {**t, "look": {**(t.get("look") or {}), g: {k: lk[k] for k in cfg["keys"][g]}}, "normal": {"suit": False, "inner": inner}}
    c.patch(f"/eras/{era}/nodes/{f['id']}", json={"traits": t}).raise_for_status()   # write (repo era.json + DB)
    back = next(x for x in c.get(f"/eras/{era}/data").json()["universe"]["figure"] if x["id"] == f["id"])   # read back
    print("  讀回", "正確" if back["traits"] == t else "不符")       # the result
