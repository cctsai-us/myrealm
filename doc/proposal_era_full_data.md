# 提案：本能寺 era.json 放進女僕、人物、Rift 的完整資料（myrealm_05，2026-11-28，等老闆 OK）
根據：老闆第 36 段（era 檔要有完整資料，池子讀它產 N 張圖）、第 23 段（時代定義時先建人物含人物女僕）。
寫入：`/home/cctsai/dev/myrealm/backend/data/eras/honnoji_1582/era.json`（只動 universe.maid.list、universe.figure、universe.rift.list）。
來源：舊 era.json（git 9ea60e3 + 工作區版本，備份在 scratchpad `era.json.before`）；設定值用 admin API 讀；persona 用
`/home/cctsai/dev/myrealm/backend/data/global/personas.json`。

## A. 一般女僕 50 位 → universe.maid.list（範本 templates/era/maid.json）
| 欄位 | 來源 |
|---|---|
| id | 新的 12 個英文字母（大小寫混合，第 37 段） |
| name | 舊 maids.list 的 zh、kana → zh_tw＝zh、ja＝zh（日文漢字名）、en＝kana 的羅馬字、zh_cn＝簡體（我轉換） |
| nickname | 沒有來源 → 4 種語言空字串 |
| site_id、event_id | 範本：指派時才填 → null |
| persona | global/personas.json 隨機抽一個，整筆放進來（第 22 段） |
| level、stats | 舊 level 1、attributes（strength/intelligence/endurance）；stamina＝設定 stamina_initial |
| weapon | universe.weapon 裡 users 含 maid 的（舊 weapon_pool）隨機 1 把的 id |
| traits.look | 舊的 15 個外觀代碼；不在 race.allow 的換成 allow 裡的（第 21 段） |
| traits.normal、battle_suit | 池子 suit=true 隨機 1 套 → {"suit": true, "id": …}（第 13 段） |
| media | {"normal": {"images": [], "videos": []}, "battle_suit": 同} |

## B. 人物 40 位 → universe.figure（範本 templates/era/figure.json）
| 欄位 | 來源 |
|---|---|
| id | 新的 12 個英文字母；頁面 figure_ids 裡的 3 個舊 uuid 一併換成對應的新 id |
| name、role | 舊 zh → 4 種語言（我翻譯） |
| gender | 有 maid 的 8 位＝female；其他 32 位沒有來源 → 空字串 |
| site_ids | 舊 sites 代碼 → DB 地點 uuid |
| persona | global/personas.json 隨機抽 |
| traits.look.female | 8 位人物女僕：舊 figure.maid 的外觀代碼；其他 32 位沒有來源 → 空 |
| traits.look.male | 沒有來源（舊 design 是一段文字，不是選項代碼）→ 空 |
| maid（8 位） | level＝設定 new_maid_level 的 figure_maid（4）；stats 隨機 new_stat_range＋stamina_initial；weapon 同 A；normal＝{"suit": false, "inner": 舊 outfit.figures 的 en}；battle_suit 同 A |

## C. Rift 50 位 → universe.rift.list（範本 templates/era/rift.json）
| 欄位 | 來源 |
|---|---|
| id | 新的 12 個英文字母（大小寫混合，第 37 段） |
| name、nickname | 沒有來源 → 空字串 |
| site_id、event_id、level | 範本：指派時才填 → null |
| gender | 沒有規則 → 空字串（要你決定） |
| stats | 隨機 new_stat_range＋stamina_initial |
| weapon | universe.weapon 隨機 1 把 |
| traits.look | rift.traits_pool 依 gender 抽；gender 沒定就無法抽 |
| traits.normal | rift 池 suit=true 隨機 1 套；battle_suit＝{}（第 16 段） |
| media | 同 A |

## 程式
用 repo 現有的 `/home/cctsai/dev/myrealm/script/era_gen_values.py`（01 寫的步驟 2，只寫 JSON 檔、讀設定 API）改成現在的範本格式；
它現在讀已搬走的 templates/maid/personas.json、figures/rift/templates/traits.json，跑不起來。改法另給完整程式碼。

---
# 已做（老闆 OK A/B/C 後，步驟 1：只搬現有資料）
era.json 現在有：universe.maid.list 50 位（id、name 4 語、nickname 空、level、strength/intelligence/endurance、15 項外觀代碼）、
universe.figure 40 位（id、name/role 4 語、gender（8 位 female）、site_ids、8 位的 female 外觀、8 位 maid 的 level 與招牌服 normal）、
頁面 figure_ids 換成新 id。還缺的由下面的程式產生。

# 步驟 2 程式碼：`/home/cctsai/dev/myrealm/script/era_gen_values.py`（整個重寫，等老闆 OK）
```python
"""Step 2 of doc/era_flow.md: fill the generated values of one era.json (templates/era.json): regular maids, figure maids,
figures, rifts. Rules: doc/era_model_owner.md; numbers: admin settings (read through the API); options: the era's own
traits_pool and weapon list; personas: backend/data/global/personas.json. Values already present are kept.
python script/env_run.py envs/.env.dev python script/era_gen_values.py <era.json> [base_url] [seed]
Reads: the settings API, the era.json, global/personas.json. Writes: only that era.json."""
import json                                                          # the files
import os                                                            # ADMIN_KEY
import random                                                        # draws
import secrets                                                       # new ids
import string                                                        # A-Za-z
import sys                                                           # args, stop with a message
from pathlib import Path                                             # paths

import httpx                                                         # settings API

DATA = Path(__file__).resolve().parents[1] / "backend" / "data"      # backend/data
ERA = Path(sys.argv[1])                                              # the era.json to fill (read, then written back)
BASE = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:4800").rstrip("/") + "/api/v1/admin"
RNG = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else None)  # a seed makes a run repeatable
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}                         # admin API auth (env only)
E4 = {"en": "", "ja": "", "zh_tw": "", "zh_cn": ""}                  # no source: empty in 4 languages
MEDIA = {"images": [], "videos": []}                                 # filled by the pool later


def setting(key: str):
    """One admin setting; stop when it cannot be read (never guess a number)."""
    try:
        r = httpx.get(f"{BASE}/settings/{key}", headers=H, timeout=15)   # GET /settings/{key}
    except httpx.HTTPError as e:                                     # type only, never values
        sys.exit(f"設定 {key} 讀取失敗：{type(e).__name__}")
    if r.status_code != 200:                                         # missing
        sys.exit(f"設定 {key} 不存在（{r.status_code}）")
    return r.json()["value"]                                         # its value


def new_id(taken: set) -> str:
    """12 letters A-Za-z, upper and lower mixed (owner 11-28), unique in this file."""
    while True:
        s = "".join(secrets.choice(string.ascii_letters) for _ in range(12))   # 12 random letters
        if s not in taken and s.lower() != s and s.upper() != s:     # new and mixed case
            taken.add(s)                                             # reserve it
            return s


def look(pool: dict, allow: dict, have: dict) -> dict:
    """Her look: keep her values; race.allow replaces only values it does not allow (11-27 #21); draw missing keys."""
    out = dict(have)                                                 # her own values first
    for key, opts in pool.items():                                   # every look key of the pool
        ok = [o["id"] for o in opts if key not in allow or o["id"] in allow[key]]   # allowed option ids
        if out.get(key) not in ok:                                   # missing or not allowed
            out[key] = RNG.choice(ok)                                # one allowed option at random
    return out


def outfit(pool: list) -> dict:
    """11-27 #13 + owner 11-28: suit=true first, one at random -> {suit, id}; else the suit=false item -> {suit, inner}."""
    suits = [x for x in pool if x.get("suit")]                       # whole suits
    if suits:
        return {"suit": True, "id": RNG.choice(suits)["id"]}         # just pick one of the suits
    parts = [x for x in pool if not x.get("suit")]                   # the per-slot item
    return {"suit": False, "inner": parts[0]["inner"]} if parts else {}   # nothing in the pool: {} (rift battle_suit)


def stats(have: dict, lo_hi: list, stamina: int) -> dict:
    """3 attributes kept or drawn in new_stat_range; stamina kept or stamina_initial."""
    lo, hi = lo_hi                                                   # e.g. [0, 20]
    out = {k: have.get(k, RNG.randint(lo, hi)) for k in ("strength", "intelligence", "endurance")}   # kept or drawn
    out["stamina"] = have.get("stamina", stamina)                    # 60 by default
    return out


era = json.loads(ERA.read_text(encoding="utf-8"))                    # the era (step 1 output)
U = era["universe"]                                                  # race, maid, rift, figure, weapon
level, rng_stat, stamina = setting("new_maid_level"), setting("new_stat_range"), setting("stamina_initial")
personas = json.loads((DATA / "global" / "personas.json").read_text(encoding="utf-8"))["personas"]   # 4 personas
weapons = [w["id"] for w in U["weapon"]]                             # this era's weapons
if not weapons:
    sys.exit("universe.weapon 是空的")                               # never invent a weapon
allow = U["race"]["allow"]                                           # skin / hair / eyes of this era
taken = set(json.dumps(era).split('"'))                              # every string already in the file (ids included)
events = sum(len(s["events"]) for s in era["sites"])                 # one maid and one rift per Event

mp = U["maid"]["traits_pool"]["female"]                              # maids are women
if len(U["maid"]["list"]) != events:                                 # 11-27 #2: maids = Events
    sys.exit(f"一般女僕 {len(U['maid']['list'])} 位，Event {events} 個，數量不同")
for m in U["maid"]["list"]:                                          # regular maids
    m.setdefault("persona", RNG.choice(personas))                    # 11-27 #22: one persona at random
    m["level"] = m.get("level") or level["reg_maid"]                 # kept, else the setting (1)
    m["stats"] = stats(m.get("stats", {}), rng_stat, stamina)
    m["weapon"] = m.get("weapon") or [RNG.choice(weapons)]           # one weapon at random
    t = m.setdefault("traits", {})                                   # look + clothes
    t["look"] = look(mp["look"], allow, t.get("look", {}))           # race override + missing keys
    t.setdefault("normal", outfit(mp["normal"]))                     # everyday clothes
    t.setdefault("battle_suit", outfit(mp["battle_suit"]))           # battle suit

for f in U["figure"]:                                                # figures (fixed for every player, 11-28 #30)
    f.setdefault("persona", RNG.choice(personas))                    # 11-27 #22
    if "maid" not in f:                                              # only 8 figures become maids
        continue
    fm = f["maid"]                                                   # her maid part
    fm["level"] = level["figure_maid"]                               # 11-27 #10: 4 (not 5)
    fm["stats"] = stats(fm.get("stats", {}), rng_stat, stamina)
    fm["weapon"] = fm.get("weapon") or [RNG.choice(weapons)]         # one weapon at random
    fm["traits"].setdefault("battle_suit", outfit(mp["battle_suit"]))   # her normal is her own outfit (step 1)

if not U["rift"]["list"]:                                            # rifts: made once, one per Event (11-27 #5)
    U["rift"]["list"] = [{"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
                          "event_id": None, "gender": "", "level": None,     # level: when assigned (11-28 #33)
                          "stats": stats({}, rng_stat, stamina), "weapon": [RNG.choice(weapons)],
                          "traits": {"look": {"female": {}, "male": {}}, "normal": {}, "battle_suit": {}},   # look / normal need a gender
                          "media": {"normal": dict(MEDIA), "battle_suit": dict(MEDIA)}} for _ in range(events)]

ERA.write_text(json.dumps(era, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # back into the same file
print(f"一般女僕 {len(U['maid']['list'])}、人物 {len(U['figure'])}（人物女僕 {sum('maid' in f for f in U['figure'])}）、"
      f"Rift {len(U['rift']['list'])} → {ERA}")
```

---
# 修正 1–3（老闆 11-28：1 = media.battle_suit 以等級 1–5 為 key；2 = Rift 性別隨機；3 = 產生人物的男性外觀；4 = NO）
`/home/cctsai/dev/myrealm/script/era_gen_values.py`：
```diff
 for f in U["figure"]:                                                # figures (fixed for every player, 11-28 #30)
     f.setdefault("persona", RNG.choice(personas))                    # 11-27 #22
+    if not f.get("gender"):                                          # 11-28 #4 NO: a figure without a maid is a man
+        f["gender"] = "female" if "maid" in f else "male"
+    if f["gender"] == "male" and not f["traits"]["look"]["male"]:    # 11-28 #3 CREATE IT: his look, drawn once, then kept
+        f["traits"]["look"]["male"] = look(U["maid"]["traits_pool"]["male"]["look"], allow, {})   # race override too
     if "maid" not in f:                                              # only 8 figures become maids
         continue
@@
 if not U["rift"]["list"]:                                            # rifts: made once, one per Event (11-27 #5)
     U["rift"]["list"] = [{"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
                           "event_id": None, "gender": "", "level": None,     # level: when assigned (11-28 #33)
                           "stats": stats({}, rng_stat, stamina), "weapon": [RNG.choice(weapons)],
-                          "traits": {"look": {"female": {}, "male": {}}, "normal": {}, "battle_suit": {}},   # look / normal need a gender
-                          "media": {"normal": dict(MEDIA), "battle_suit": dict(MEDIA)}} for _ in range(events)]
+                          "traits": {"look": {"female": {}, "male": {}}, "normal": {}, "battle_suit": {}},   # filled below
+                          "media": {"normal": dict(MEDIA)}} for _ in range(events)]
+rp = U["rift"]["traits_pool"]                                        # the era's rift pools (female / male)
+for r in U["rift"]["list"]:                                          # every rift, new or kept
+    r["gender"] = r.get("gender") or RNG.choice(["female", "male"])  # 11-28 #39: random
+    lk = r["traits"]["look"]                                         # {female: {}, male: {}}
+    lk[r["gender"]] = look(rp[r["gender"]]["look"], allow, lk.get(r["gender"], {}))   # his / her look, race override
+    r["traits"]["normal"] = r["traits"].get("normal") or outfit(rp[r["gender"]]["normal"])   # disguise clothes
+    r["traits"]["battle_suit"] = {}                                  # 11-27 #16: mask only
+    bs = r["media"].get("battle_suit")                               # 11-28 #1: one picture set per mask level
+    if not isinstance(bs, dict) or set(bs) != {"1", "2", "3", "4", "5"}:
+        r["media"]["battle_suit"] = {str(n): dict(MEDIA) for n in range(1, 6)}   # level is known only when assigned
```
