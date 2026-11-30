# 檢查：本能寺 era.json 範本 vs 01 產生後的版本（myrealm_04，2026-11-27 21:50）

比對的兩個檔案（scratchpad 和 `/media/.../era_work_20261127/` 各有一份，兩份逐位元組相同）：
- 範本：`honnoji_era_proposed.json`
- 產生後：`honnoji_era_gen.json`，由 `script/era_gen_values.py` 讀範本後寫出

## 一、會建立或更新這兩份 JSON 的程式（逐行讀過）
| 程式 | 做什麼 |
|---|---|
| `scratchpad/era_fix/convert.py`（60 行） | 從舊 era.json 轉出 `era_new.json`。產出的格式和現在的範本**不一樣**（figure 是 dict、只有 8 位；沒有 sites、traits_pool） |
| （沒有程式） | **範本 `honnoji_era_proposed.json` 沒有任何留下來的程式能產生它**：sites、40 位人物、traits_pool、suit 旗標、4 種語言都是之後直接改檔，程式沒有存檔 |
| `script/era_gen_values.py`（118 行） | 唯一寫出 gen.json 的程式：只改 `maid.list`、`figure[].maid`、新增 `rift.list`；sites、race、weapon 原樣不動（已比對） |
| `script/era_gen_media.py`、`era_25d.py`、`era_rift_mask*.py` | 只**讀** gen.json，不寫回。**沒有任何程式把 media 網址寫回 JSON**（流程第 3 步沒做） |

## 二、traits 有沒有在（照老闆的定義 `doc/era_model_owner.md`）
| 項目 | 老闆的定義 | 範本 | 產生後 |
|---|---|---|---|
| 一般女僕 50 位 traits | look + normal + battle_suit | look 有；normal、battle_suit 是空 `{}` | 三項都有 |
| 一般女僕 persona | 從範本隨機抽一個（第 22 段） | null | **只有 `"cand1"`～`"cand4"` 四個代號字串**，persona 的內容（個性、說話方式、背景）沒有放進來；personas.json 也只有 4 個 |
| 人物女僕 8 位 traits | 同一般女僕 | 在 `figure[].maid.traits`：look、normal 有；battle_suit 空 | 有，但 normal 的 `id` 是抽到的服裝（例：`buke_koshimaki`），slots 卻被她自己的打掛蓋掉，**id 和內容對不上** |
| 32 位男性人物 traits | 每位人物都有 personas 和 traits（原話） | **沒有 traits** | **沒有 traits**（程式跳過沒有 `maid` 的人物） |
| 40 位人物 personas | 每位人物都有 | **全部 null** | **全部 null**（程式沒處理） |
| Rift traits | 和女僕同一套 traits（normal + battle_suit） | 只有 traits_pool | 每位只有 look、normal；**沒有 battle_suit 這個 key**（老闆說留空，不是拿掉） |
| Rift look 的來源 | 以 template 為基礎 | `rift.traits_pool.look` 只有 hair_style 一項 | 其他 15 項從 `figures/rift/templates/traits.json` 抽；**那是竊賊時期的範本**（檔案說明寫「時間竊賊團」），老闆已拿掉竊賊 |
| Rift 性別 | — | 髮型、服裝選項都標了 gender | **程式沒照 gender 抽**：50 位裡 21 位髮型性別不對（例：男性抽到垂髮 suberakashi、女性抽到茶筅髷），28 處服裝性別不對（例：男性穿 noblewoman、女性戴烏帽子） |
| Rift id、名字 | — | — | **沒有 id**，只有 site + event_no |
| 武器 | universe.weapon | 14 件 | 有，但**沒有分給任何女僕或 Rift**（老闆還沒給規則） |
| 每項 4 種語言 | 第 14 段 | 選項有 name 4 語 | 抽到的值只存 id，名稱要回 pool 查（沒有缺，但 Rift normal 的 slots 也只存 id） |
| media | 每項有 order | 有，全部 `asset_id`/`url` 是 null | 同左，全部 null |
| Rift 面具 | 不分時代，共用一份（第 25 段） | 沒有 mask | 沒有（符合第 25 段） |
| 等級 | Rift 照 rift_level_dist | — | 25/13/7/4/1，符合 |

## 三、其他發現
- 一般女僕有 4 位的 look 在產生時被改了（race.allow 蓋掉不允許的值；照第 21 段）。
- `height_cm`（例 156）和 look 的 `height`（例 short）兩個欄位並存，程式沒有對齊。
- `era_gen_values.py` 讀的 `personas.json` 是女僕聊天用的 4 個候選人設，不是「persona 範本」；persona 範本在管理網站還沒有（`admin_managed.md` A 表）。
