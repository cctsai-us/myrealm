"""A scene picture failed the full-size check (owner 12-01): add one fix sentence to each failed page's scene.edit,
then regen only those pages of the event (render:scene). The pictures are kept; the new ones come back as HELD.
  python script/env_run.py envs/.env.dev python -I script/scene_cards/fix_regen.py <era> <event_id> "<page_id>=<fix>" ...
Keys come from env_run (never in argv); every write goes through the admin API (repo era.json first, then the DB)."""
import os, sys                                                       # keys from the environment, arguments
import httpx                                                         # admin API

API = os.environ.get("ADMIN_API", "https://mymaid-admin-dev1.yoii.ai/api/v1/admin")   # dev by default
era, ev, *pairs = sys.argv[1:]                                       # era code, event id, page_id=fix ...
h = {"X-Admin-Key": os.environ["ADMIN_KEY"], "CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}  # never printed
c = httpx.Client(base_url=API, headers=h, timeout=120)               # one client
d = c.get(f"/eras/{era}/data").raise_for_status().json()             # era.json via the API
pages = {p["id"]: p for s in d["sites"] for e in s["events"] if e["id"] == ev for p in e["pages"]}   # this event's pages
ids = []                                                             # the pages to draw again
for x in pairs:
    pid, fix = x.split("=", 1)                                       # page id, the sentence to add
    if pid not in pages:
        sys.exit(f"停：{pid} 不是 {ev} 的頁")                          # never touch another event
    sc = dict(pages[pid]["scene"])                                   # the page's scene block
    if fix not in (sc.get("edit") or ""):                            # add it once
        sc["edit"] = ((sc.get("edit") or "").rstrip() + " " + fix).strip()
    c.patch(f"/eras/{era}/nodes/{pid}", json={"scene": sc}).raise_for_status()   # the page goes back to pending
    ids.append(pid)
print(c.post(f"/eras/{era}/events/{ev}/regen", json={"page_ids": ids}).raise_for_status().json())   # one job for these pages
