# 提案：女僕服裝的穿著規範沒進提示詞（handoff C1）v0.01，2026-11-27

## 問題（我查過）
- `era.json` 的 `outfit.dress_code._comment` 寫「prompt 會自動加上 rule 與 negative」。
- 實際上 `backend/controller/outfit_render.py` 只加了 negative（第 119 行）；`rule` 一個字都沒進提示詞。`rule` 的內容是「只能穿和服、衣領合到脖子」。
- honnoji 有 9 件女僕一般服裝，其中 4 件自己的描述沒寫衣領：`kosode_work`、`kosode_travel`、`buke_uchikake`、`ama`。抽到這 4 件時，提示詞裡完全沒有「衣領合上」。
- 鈴音（maid_005）抽到的是 `kosode_travel`，圖就露出來了。

## 方案 A：只改資料，不改程式
只改 `backend/data/eras/honnoji_1582/era.json`：4 件服裝的 `en` 補上衣領和長度，另外把 `_comment` 改成符合現況。
```json
"kosode_work":   "ankle-length kosode tucked up to mid-calf with hashori, closed overlapping collar up to the neck, tasuki cord tying back the sleeves, narrow obi, katsura-zutsumi headcloth, waraji sandals",
"kosode_travel": "kosode tucked up to mid-calf for travel, closed overlapping collar up to the neck, kyahan shin wraps, waraji sandals, ichime-gasa wide hat with a sheer veil",
"buke_uchikake": "long silk uchikake outer robe worn open over a closed ankle-length kosode, kosode collar closed up to the neck, floor-length, patterned brocade",
"ama":           "plain grey-black Buddhist nun robe over white kosode, closed collar up to the neck, white head cloth covering the hair, juzu prayer beads",
"_comment": "1582 年日本的穿著規範。negative 會自動加進提示詞；rule 是給寫服裝的人看的，每件服裝的 en 都要自己寫到衣領合上、長度到腳踝"
```
- 好處：不用改程式，內容都在 JSON 裡（規則 6）。
- 壞處：以後新增服裝時，要記得自己寫衣領。

## 方案 B：改程式，把 rule 接到服裝描述後面
- myrealm_02 提過這個做法。你當時回「NO. WRITE UP EVERYTHING…」，看不出是否定這個做法，還是叫它停手、改寫交接文件。
```python
rule = (outfit.get("dress_code") or {}).get("rule")                  # the era's dress rule from era.json
...
"prompt": prompt.format(look=look, uniform=", ".join(x for x in (wear, rule) if x))   # her outfit + the era's rule
```
- 好處：每件服裝都會自動帶上規範。
- 壞處：要改程式（2 行）。

## 驗證（核准後才做）
1. 用 maid_id 重畫鈴音一次：`POST /admin/eras/honnoji_1582/maids {"maid_id": "01a21e54-c778-78d2-9e1b-75487a7cf94c"}`。舊圖保留，不退件。
2. 新圖放大到 100% 檢查衣領和長度，再傳到 Mac。
