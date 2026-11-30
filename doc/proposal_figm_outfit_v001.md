# 提案：人物女僕（fig-m）的服裝描述與合併 v0.01（2026-11-27）

## 我查到的問題（honnoji 的 8 位人物女僕，我逐一看過）
1. **同一套服裝寫了 4 次，內容還不一樣**
   - `figures.<code>.design.outfit`：中文一句。
   - `design.detail.outfit_layers`：中文分層。
   - `outfit.figures.<code>.layers`：中文分層，跟上一個重複。
   - `outfit.figures.<code>.en`：程式只用這個。
2. **en 比分層少**
   - 8 位都沒寫腰帶，只有千代例外；也沒寫配件（檜扇、念珠、懷劍）。
   - 也沒寫「小袖衣領合上、長到腳踝」。打掛是敞開穿的外袍，所以 en 裡完全沒有遮住身體的字。
3. **`design.prompt` 是一整段人物提示詞**，裡面有她的長相、體型、服裝和構圖，跟女僕自己的外觀屬性衝突。產女僕的程式不用它。
4. **沒有分部位**：便服池的 en 是一整句，人物的 en 也是一整句，所以沒辦法做到「重疊的部位用她的，其他接在後面」。

## 提案：服裝改成分部位（便服池、戰鬥服、人物都用同一種格式）
```json
"kosode_kinagashi": {"for": "maid", "weight": 10, "zh": "町家小袖（著流し）",
  "slots": {"inner": "ankle-length kosode of plain cotton, closed overlapping collar up to the neck",
            "sash": "narrow obi sash", "feet": "zori sandals"}}
"figures.nohime.outfit": {"zh": "安土城正室的打掛裝束",
  "slots": {"outer": "deep purple uchikake robe with gold butterfly patterns, worn open",
            "inner": "white ankle-length kosode, closed overlapping collar up to the neck",
            "sash": "narrow obi", "hands": "holding a hinoki folding fan"}}
```
- 部位固定 7 個：`outer`、`inner`、`sash`、`legs`、`feet`、`head`、`hands`。
- 刪掉重複的欄位：`design.outfit`、`design.detail.outfit_layers`、`outfit.figures`。`design.prompt` 只給人物立繪用，不進女僕提示詞。

## 程式：合併規則（`controller/outfit_render.py`）
```python
SLOTS = ("outer", "inner", "sash", "legs", "feet", "head", "hands")    # fixed slot order of an outfit

def wear_text(pool: dict, own: dict | None, rule: str | None) -> str:   # one outfit sentence for the prompt
    s = dict(pool.get("slots") or {})                                # the dress picked from the pool
    s.update((own or {}).get("slots") or {})                         # her slots override the same slots, others stay
    parts = [s[k] for k in SLOTS if s.get(k)]                        # in body order, empty slots skipped
    return ", ".join(parts + ([rule] if rule else []))               # + the era's dress rule, always
```
濃姬抽到 `kosode_kinagashi` 的結果：
`deep purple uchikake … worn open, white ankle-length kosode, closed overlapping collar up to the neck, narrow obi, zori sandals, holding a hinoki folding fan, authentic Sengoku-period … collar closed and overlapped up to the neck`
- 外袍、內層、腰帶、手持物用她的。
- 鞋用池子的，因為她沒寫鞋。

## 女僕的主人（我查過 dev DB 和程式）
- `game.maid.player_id` 可以是空值（nullable = YES）。
- dev 有 22 位女僕：**20 位沒有主人**，2 位是 cctsai_super（鈴音、凜）。
- 程式裡建女僕的 3 個入口都會帶玩家，沒帶就用 `super_player_id`。但 `add_roll()` 的預設值是 None，欄位又允許空值，所以擋不住。
- 提案分兩步，等這項做完再提：
  1. migration：先把 20 位補成 cctsai_super，再把欄位改成 NOT NULL；
  2. `add_roll()` 的 `player_id` 改成必填。

## 核准後的順序（一次一項）
1. honnoji era.json：9 件便服、10 件戰鬥服、8 位人物改成分部位，刪掉重複欄位。原檔另存備份。
2. 程式：加 `wear_text()`，`draw()` 改用它；README 改寫格式說明。
3. 測試，再重畫鈴音和一位人物女僕，我放大到 100% 檢查後傳 Mac。
