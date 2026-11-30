# 提案：era.json 範本清理 v0.01（2026-11-27）

這份是範本格式的清理，27 個時代都適用。下面每一條我都用 27 個 era.json、eras.json 和讀取它們的程式比對過。
規則：同一件事只寫在一個地方，程式不讀的欄位刪掉。核准前一個字都不改。

## A. 跟 eras.json 重複（程式從 eras.json 讀，`controller/era.py:13`）
| era.json 欄位 | 重複的來源 | 提案 |
|---|---|---|
| `no`、`region`、`name`、`women` | eras.json 同名欄位，值一樣 | 刪掉，以 eras.json 為準 |
| `year`（1582）、`summary` | eras.json 的 `years`、`summary`，兩邊的值還不一樣 | 刪掉，以 eras.json 為準 |
| `sites`（10 個代碼） | `sites/` 資料夾和各 `site.json` | 刪掉 |
| `race.region` | eras.json 的 `region` | 刪掉 |

## B. 人物（figures）的資料散在三處
| 資料 | 現在出現的地方 | 提案 |
|---|---|---|
| 服裝 | `figures.<code>.design.outfit`（中文一句）、`design.detail.outfit_layers`、`outfit.figures.<code>`（zh、layers、en） | 只留 `figures.<code>.outfit {zh, layers, en}`，刪掉 `outfit.figures` |
| 年齡外觀 | `design.age_look`、`outfit.figures.<code>.age.zh` | 只留 `figures.<code>.age {zh, en}` |
| 身高 | `design.height_cm`、`figures.<code>.maid.height_cm` | 只留 `maid.height_cm` |
| 代碼 | `figures.<code>.id` 和 key 本身 | 刪掉 `id` |

## C. 穿著規範 `outfit.dress_code`
| 欄位 | 現況 | 提案 |
|---|---|---|
| `men`、`women`（可穿的衣物清單） | 程式不讀 | 刪掉，或改成寫服裝時的參考註解 |
| `forbidden`（中文禁止清單） | 跟 `negative` 內容重複 | 刪掉，只留 `negative` |
| `rule` | 程式沒用到，這是 bug | 留著，改程式讓每位女僕的提示詞都套上 |

## D. 武器、竊賊、女僕名單
- `weapon_pool[]`：
  - `name.zh_tw` 跟 `zh` 一樣；
  - `id` 等於「時代.key」；
  - 另有 `uuid`。

  提案只留 `key`、`name {zh_tw, zh_cn, ja, en}`、`en`、`stat`、`users`、`weight`、`bonus`；`id` 和 `uuid` 由程式產生。
- `thieves.archetypes[].clothes`：16 個裡有 5 個跟 `outfit_pool.clothes` 的 en 一字不差。提案改成 `clothes: ["<outfit_pool id>"]`，只引用 id。
- `maids.list[].level`、`attributes`（strength 等）：產女僕的程式不讀。提案刪掉，或等數值系統設計好再加。

## E. 註解
- 好幾段 `_comment` 寫的是「全部是提案，待 CC 決定」或「取值見 Downloads/maid_traits.json」，已經過時。
- 提案：欄位說明只寫在 `README.md`，era.json 裡不放 `_comment`。

## 核准後的做法
1. 先改 `README.md` 的格式說明。
2. 再改讀取的程式：`outfit_render.py`、`catalog.py`、`era.py`。
3. 寫一支一次性的轉換工具，放在 `script/`，同樣要你核准，把 27 個 era.json 轉成新格式；原檔另存備份。
4. 最後跑測試，並在 dev 上用 API 重讀一次驗證。
