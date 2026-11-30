# 提案：每個時代產生 50 位一般女僕 + 50 位 Rift 的資料，每位都有那個時代的名字（myrealm_05，2026-11-28，等老闆 OK）

## 一、名字從哪裡來（要你選一個）
| 選項 | 做法 | 費用 |
|---|---|---|
| 1（建議） | 本機 Gemma（gemma3_12b_chat）經 gpu_mgmt 產生：給它時代名稱、年份、地區、性別、人數、已用過的名字，回 JSON（en、ja、zh_tw、zh_cn）。專案已經用同一個 kind 做女僕聊天（`backend/controller/maid_chat.py` 第 56 行） | 0（本機 GPU） |
| 2 | 企劃提供每個時代的名字清單，放在資料裡；程式只抽 | 0，但現在一份清單都沒有 |
提示詞放在管理網站的設定 `char_name_prompt`（不寫死在程式裡），會記進 `doc/admin_managed.md`。

## 二、檔案
| 檔案 | 新／改 | 做什麼 |
|---|---|---|
| `/home/cctsai/dev/myrealm/script/era_gen_values.py` | 改 | 一般女僕、Rift 不足 Event 數就補到 Event 數；每位新角色全部欄位都產生（下面第三節）；名字一次向 Gemma 要一批 |
| 管理網站設定 `char_name_prompt` | 新增一筆設定（從管理網站的設定頁新增） | 名字提示詞，{era}、{year}、{region}、{gender}、{count}、{taken} 由程式填 |

## 三、每位新角色怎麼產生
| 欄位 | 一般女僕 | Rift |
|---|---|---|
| id | 12 個英文字母（第 37 段） | 同左 |
| gender | female（女僕都是女性） | 隨機 female / male（第 39 段） |
| name | Gemma，4 種語言；同一時代內不重複，也不跟人物重名 | 同左 |
| nickname | 空（沒有來源；要的話也可以請 Gemma 一起產，等你決定） | 同左 |
| site_id、event_id | null（指派時填） | 同左 |
| level | 設定 new_maid_level.reg_maid（1） | null（指派時才知道，第 33 段） |
| persona | global/personas.json 隨機 1 個 | 要有（第 41 段，取代第 4 段）；範本 rift.json 目前沒有 persona 欄位 |
| stats | 3 屬性隨機 new_stat_range、stamina＝stamina_initial | 同左 |
| weapon | universe.weapon 隨機 1 把（第 38 段：沒有限制） | 同左 |
| traits.look | maid.traits_pool.female.look 隨機，race.allow 蓋過 | rift.traits_pool.<gender>.look 隨機，race.allow 蓋過 |
| traits.normal、battle_suit | 池子先找 suit=true 隨機 1 套 | normal 同左；battle_suit＝{}（第 16 段） |
| media | normal、battle_suit 各 {images: [], videos: []} | normal 同左；battle_suit 以 "1"–"5" 為 key（第 33 段） |
已經有的角色（例如本能寺從舊資料搬來的 50 位女僕）不重產，只補缺的欄位。

## 四、名字的程式碼（加進 era_gen_values.py）
```python
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))   # use the backend's gpu_mgmt client
from provider import gpu_mgmt                                        # the only way to the GPUs (Gemma)

LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # every name in 4 languages (11-27 #14)


def names(gender: str, count: int, taken: set[str]) -> list[dict]:
    """count new names of this era from Gemma; none may repeat a name already used in this era (any language)."""
    tpl = setting("char_name_prompt")                                # the prompt, edited on the admin site
    out = []                                                         # the names accepted so far
    for _ in range(5):                                               # at most 5 rounds, then stop (never invent)
        need = count - len(out)                                      # still missing
        if need <= 0:
            break
        msg = tpl.format(era=era["name"]["en"], year=era["year"], region=REGION,   # REGION: game.era.region via GET /eras
                         gender=gender, count=need, taken=", ".join(sorted(taken)))   # fill the template
        try:
            txt = gpu_mgmt.chat("gemma3_12b_chat", [{"role": "user", "content": msg}], 120)   # local Gemma, free
            got = json.loads(txt[txt.find("["): txt.rfind("]") + 1])  # the JSON list in the answer
        except (gpu_mgmt.GpuUnavailable, ValueError) as e:           # no GPU / not JSON: next round
            print(f"名字第 {_ + 1} 輪失敗：{type(e).__name__}")
            continue
        for n in got:                                                # every proposed name
            if not isinstance(n, dict) or not all(isinstance(n.get(k), str) and n[k].strip() for k in LANGS):
                continue                                             # all 4 languages, none empty
            if any(n[k] in taken for k in LANGS):                    # already used in this era
                continue
            out.append({k: n[k].strip() for k in LANGS})             # accepted
            taken.update(n[k] for k in LANGS)                        # no repeat after this
    if len(out) < count:
        sys.exit(f"名字只拿到 {len(out)}／{count} 個，停止（不會自己編）")
    return out[:count]
```
`REGION`＝`GET /api/v1/admin/eras` 裡 code＝era.json 所在資料夾名（honnoji_1582）那一筆的 region（範本的 race 沒有 region）。
`taken` 一開始＝這個時代已有的所有名字（一般女僕、人物、Rift 的 4 種語言）。

## 五、`char_name_prompt` 的初稿（老闆 11-28：選 1，一定要指定時代，只要那個時代流行的名字；從管理網站新增）
```
You name characters for a game set in {era}, {region}, in the year {year}.
List {count} {gender} given names that were popular and common among ordinary people in exactly that time and place.
Only names that were really used then; no modern names, no names from other periods or countries, no famous historical people.
None of these may be used: {taken}.
Answer only a JSON array; each item: {{"en": romanized, "ja": Japanese, "zh_tw": Traditional Chinese, "zh_cn": Simplified Chinese}}.
```
（JSON 的大括號寫成 `{{ }}`，因為程式用 format 填 {era}、{region}、{year}、{gender}、{count}、{taken}。）
- {era}＝era.json 的 name.en（例如 Honno-ji Incident），{year}＝year（1582），{region}＝game.era 的 region（japan）。

---
## 六、`/home/cctsai/dev/myrealm/script/era_gen_values.py` 的修改（完整差異，等老闆 OK）
### 6-1 檔頭 import 與常數（加在 `import httpx` 後面）
```python
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))   # use the backend's gpu_mgmt client
from provider import gpu_mgmt                                        # the only way to the GPUs (local Gemma)

LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # every name in 4 languages (11-27 #14)
NAME_KIND = "gemma3_12b_chat"                                        # the same kind the maid chat uses
```
### 6-2 加 `names()`（第四節的程式碼，region 改用 REGION）
### 6-3 主程式：讀資料的地方
```diff
-personas = json.loads((DATA / "global" / "personas.json").read_text(encoding="utf-8"))["personas"]   # 4 personas
+personas = json.loads((DATA / "global" / "personas" / "maid.json").read_text(encoding="utf-8"))["personas"]   # maids
+rift_personas = json.loads((DATA / "global" / "personas" / "rift.json").read_text(encoding="utf-8"))["personas"]   # 11-28 #41
+try:                                                                 # game.era.region (the race template has none)
+    eras = httpx.get(f"{BASE}/eras", headers=H, timeout=15).json()   # GET /eras
+except httpx.HTTPError as e:                                         # type only
+    sys.exit(f"時代清單讀取失敗：{type(e).__name__}")
+REGION = next((x["region"] for x in eras if x["code"] == ERA.parent.name), None)   # folder name = game.era.code
+if REGION is None:
+    sys.exit(f"DB 沒有時代 {ERA.parent.name}")
+used = {n[k] for c in U["maid"]["list"] + U["figure"] + U["rift"]["list"] for n in (c.get("name") or {},)
+        for k in LANGS if n.get(k)}                                  # every name already in this era
```
### 6-4 一般女僕：不足 Event 數就補，沒名字的一次向 Gemma 要
```diff
-if len(U["maid"]["list"]) != events:                                 # 11-27 #2: maids = Events
-    sys.exit(f"一般女僕 {len(U['maid']['list'])} 位，Event {events} 個，數量不同")
+if len(U["maid"]["list"]) > events:                                  # 11-27 #2: maids = Events, never more
+    sys.exit(f"一般女僕 {len(U['maid']['list'])} 位，多於 Event {events} 個")
+while len(U["maid"]["list"]) < events:                               # new maids up to the Event count
+    U["maid"]["list"].append({"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
+                              "event_id": None, "level": level["reg_maid"], "stats": {}, "weapon": [],
+                              "traits": {"look": {}}, "media": {"normal": dict(MEDIA), "battle_suit": dict(MEDIA)}})
+nameless = [m for m in U["maid"]["list"] if not all(m["name"].get(k) for k in LANGS)]   # still without a name
+for m, n in zip(nameless, names("female", len(nameless), used)):     # names of that time and place (11-28 #42)
+    m["name"] = n
```
（後面原本的 `for m in U["maid"]["list"]:` 迴圈不變：persona、level、stats、weapon、look、normal、battle_suit。）
### 6-5 Rift：整段換掉
```python
if len(U["rift"]["list"]) > events:                                  # one per Event, never more
    sys.exit(f"Rift {len(U['rift']['list'])} 位，多於 Event {events} 個")
while len(U["rift"]["list"]) < events:                               # new rifts up to the Event count (11-27 #5)
    U["rift"]["list"].append({"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
                              "event_id": None, "gender": "", "level": None,   # level: when assigned (11-28 #33)
                              "stats": {}, "weapon": [], "traits": {"look": {"female": {}, "male": {}}},
                              "media": {"normal": dict(MEDIA)}})
rp = U["rift"]["traits_pool"]                                        # the era's rift pools (female / male)
for r in U["rift"]["list"]:                                          # every rift, new or kept
    r["gender"] = r.get("gender") or RNG.choice(["female", "male"])  # 11-28 #39: random
    g = r["gender"]                                                  # his / her gender
    mine = [p for p in rift_personas if p["id"].startswith(f"rift_{g[0]}_")]   # rift_m_* / rift_f_*
    r.setdefault("persona", RNG.choice(mine))                        # 11-28 #41: from global/personas/rift.json
    r["stats"] = stats(r.get("stats", {}), rng_stat, stamina)        # kept or drawn
    r["weapon"] = r.get("weapon") or [RNG.choice(weapons)]           # 11-28 #38: any weapon
    lk = r["traits"].setdefault("look", {"female": {}, "male": {}})  # {female: {}, male: {}}
    lk[g] = look(rp[g]["look"], allow, lk.get(g, {}))                # his / her look, race override
    r["traits"]["normal"] = r["traits"].get("normal") or outfit(rp[g]["normal"])   # disguise clothes
    r["traits"]["battle_suit"] = {}                                  # 11-27 #16: mask only
    bs = r["media"].get("battle_suit")                               # one picture set per mask level (11-28)
    if not isinstance(bs, dict) or set(bs) != {"1", "2", "3", "4", "5"}:
        r["media"]["battle_suit"] = {str(n): dict(MEDIA) for n in range(1, 6)}   # level known only when assigned
for g in ("female", "male"):                                         # names, one Gemma batch per gender
    nameless = [r for r in U["rift"]["list"] if r["gender"] == g and not all(r["name"].get(k) for k in LANGS)]
    for r, n in zip(nameless, names(g, len(nameless), used)):        # names of that time and place (11-28 #42)
        r["name"] = n
```
### 6-6 執行前要先有
- 管理網站設定 `char_name_prompt`（第五節初稿，你改過後從設定頁新增）。
- 執行：`python script/env_run.py envs/.env.dev python script/era_gen_values.py backend/data/eras/honnoji_1582/era.json http://127.0.0.1:4800`
