"""Scene cards -> era.json (owner OK 11-29): per event (card line-1 title == title.zh_tw) copy the card's prompts verbatim into
event.scene_prompt {common, negative, card} and pages[].scene.prompt; register original/pN_* (not *reference*) as the page's
base photo (POST /pages/{id}/base). Missing text stays "" and is listed. Dry run unless --apply. Keys come from env_run."""
import argparse, json, os, re, shutil, sys                           # CLI, print, env, card text, copy, exit
from pathlib import Path                                             # paths
import httpx                                                         # admin API
ap = argparse.ArgumentParser(); ap.add_argument("src_era"); ap.add_argument("assets")   # mac_sync era folder; ASSET_ROOT
ap.add_argument("--era", required=True); ap.add_argument("--api", required=True)         # honnoji_1582; .../api/v1/admin
ap.add_argument("--card", action="append", default=[]); ap.add_argument("--apply", action="store_true")   # folder=vX.XX; write
a = ap.parse_args(); pick = dict(c.split("=") for c in a.card)       # chosen card version per event folder
h = {"X-Admin-Key": os.environ["ADMIN_KEY"], "CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],
     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}   # never in argv
c = httpx.Client(base_url=a.api, headers=h, timeout=120)             # one client
d = c.get(f"/eras/{a.era}/data").raise_for_status().json()           # era.json via API
events = {e["title"].get("zh_tw"): e for s in d["sites"] for e in s["events"]}   # title -> event
one = lambda pat, t: (m.group(1).strip() if (m := re.search(pat, t, re.M)) else "")   # first match or ""
for folder in sorted(p for p in Path(a.src_era).glob("sites/*/*") if p.is_dir()):   # every event folder on the Mac
    cards = sorted(folder.glob("*scene_cards*.md"))                  # its card versions
    if not cards: continue                                           # nothing to import
    if len(cards) > 1:                                               # two versions: the owner picks
        cards = [x for x in cards if pick.get(folder.name) and pick[folder.name] in x.name]
        if len(cards) != 1: print(f"停：{folder.name} 有多版場景卡，請用 --card {folder.name}=v0.0N"); continue
    card = cards[0]; t = card.read_text()                            # the card text
    ev = events.get(one(r"：(.+?)的 3 張", t.splitlines()[0]))        # its era.json event
    if not ev:                                                       # card titled by the site: the event whose pages name these photos
        names = {f.name for f in (folder / "original").glob("*")}
        hits = [e for e in events.values() if e["pages"] and all(p["scene"].get("source") in names for p in e["pages"])]
        ev = hits[0] if len(hits) == 1 else None
    if not ev: print(f"停：{folder.name} 標題對不到 event"); continue  # never guess
    sp = {"common": one(r"^\s*- 共通：(.+)$", t), "negative": one(r"^\s*- 負面提示詞[^：]*：(.+)$", t), "card": card.name}
    print(f"\n{folder.name} → {ev['id']}  card={card.name}\n  common={sp['common'][:70]!r}\n  negative={sp['negative'][:70]!r}")
    if a.apply: c.patch(f"/eras/{a.era}/nodes/{ev['id']}", json={"scene_prompt": sp}).raise_for_status()   # event level
    for n, pg in enumerate(ev["pages"], 1):                          # page 1..3
        prompt = one(rf"^\s*- (?:第 {n} 頁|0{n}[a-z]?)：(.+)$", t)    # 「第 N 頁：」 or 「0N：」/「0Na：」
        prompt = re.sub(r"（[^（）]*）\s*$", "", prompt).strip()       # owner 11-29: drop a trailing Chinese note （…）
        base = [f for f in (folder / "original").glob("*") if re.match(rf"(p{n}_|0{n})", f.name) and "reference" not in f.name]
        if len(base) > 1:                                            # several candidates: the one era.json names for this page
            base = [f for f in base if f.name == pg["scene"].get("source")]
        print(f"  p{n} {pg['id']} base={[f.name for f in base]} prompt={prompt[:60]!r}")   # what would be written
        if len(base) != 1: print(f"  停：p{n} 底圖不是剛好一張"); continue   # never guess
        if not a.apply: continue                                     # dry run
        dst = Path(a.assets) / "scene_base" / a.era / ev["id"] / f"{pg['id']}{base[0].suffix.lower()}"   # under ASSET_ROOT
        dst.parent.mkdir(parents=True, exist_ok=True); dst.exists() or shutil.copy2(base[0], dst)   # copy once, keep
        b = c.post(f"/eras/{a.era}/pages/{pg['id']}/base", json={"path": str(dst)}).raise_for_status().json()   # register
        scene = {**pg["scene"], "base_asset_id": b["base_asset_id"], "prompt": prompt}   # existing fields kept
        c.patch(f"/eras/{a.era}/nodes/{pg['id']}", json={"scene": scene}).raise_for_status(); print("  已寫入")
