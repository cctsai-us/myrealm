# eras：Era → Site → Event

三層的名稱（CC 2026-11-26 決定）：**Era**（時代）→ **Site**（地點）→ **Event**。第三層一律稱 Event，不再用「史實」。
內容只取自企劃書與已提供的人物資料；還沒定的值一律是 `null`，之後補。

```
eras/
├─ README.md
├─ eras.json                         27 個時代（企劃書「附錄：時代提案」原文）
└─ honnoji_1582/                     一個時代一個資料夾（目前只有本能寺之變）
   ├─ era.json                       這個時代的資料與地點清單
   └─ sites/
      ├─ 01_azuchi/site.json         一個地點一個資料夾
      ├─ …
      └─ 10_yamazaki/site.json
```

## eras.json（每個時代）

| 欄位 | 說明 |
|---|---|
| `no`、`id` | 編號（附錄順序）與代號，例如 `honnoji_1582` |
| `region`、`region_zh` | 地區代號與中文 |
| `name` | 時代名稱 `{zh}` |
| `years` | 年份（原文，例如「西元前 33–7」「1930 年代」） |
| `summary` | 主要事件 `{zh}` |
| `women` | 女性人物候選 `{zh}`（原文） |
| `sites_dir` | 已有地點資料時，指向 `<era>/sites`；還沒有是 `null` |
| `era_file` | 這個時代的 `era.json` 路徑（每個時代都有一份） |

時代只用來規劃，玩家在遊戲裡看不到（企劃書「地點的推進」）。

## era.json

| 欄位 | 說明 |
|---|---|
| `id`、`no`、`region`、`name`、`year`、`summary`、`women` | 同上 |
| `sites` | 這個時代的地點代號，依時間順序 |
| `race` | 這個時代的人種：`region` 與允許的膚色／髮色／眼色 `allow`、負面提示 `negative`（竊賊與路人都照這裡） |
| `outfit` | 服裝（CC 11-26、11-27）：`normal`、`battle_suits`、`dress_code`、`figures` 放在這裡 |
| `outfit.dress_code` | 穿著規範：男女可穿的衣物、`rule`、禁止項目 `forbidden`、負面提示 `negative`；所有人物的 prompt 都自動套用 |
| `outfit.normal` | 這個時代的一般服 `{id, zh, en, for, weight, src}`；for：maid / man；src：資料來源。一般女僕的基本立繪從 for=maid 的照 weight 抽 |
| `outfit.battle_suits` | 女僕在這個時代的戰鬥服池 `{id, zh, en, for, weight, src}`；一般女僕與人物女僕共用 |
| `outfit.figures.<code>` | 人物女僕的招牌服 `{zh, layers, en, age}`（基本立繪穿這套）；一般服池 = 這套 + outfit.normal |
| `weapon_pool` | 這個時代可撿、可練的武器 `{id, zh, en, stat, users[maid/bandit], weight, bonus}`；地點決定後女僕從這裡隨機拿 1 把，竊賊產生時也從這裡抽 |
| `special_move_pool` | 這個時代能學的必殺技（預設空） |
| `thieves` | 這個時代的竊賊：典型人物 `archetypes`（性別、年齡、可用體型、服裝、顏色、髮型、頭部、手上東西、鞋）與服裝字詞 `outfit_pool` |

## site.json（每個地點）

| 欄位 | 說明 |
|---|---|
| `id`、`no` | 地點代號與編號（第一個時代 1–10） |
| `name` | 地點名稱 `{zh, en}` |
| `era` | 所屬時代：`{id, zh, year}` |
| `date` | 舊曆日期 `{calendar, from, to}` |
| `region` | 地區代號，決定竊賊的人種（對應 `figures/rift/templates/traits.json` 的 `region`） |
| `summary` | 一句話的地點摘要 |
| `letter` | 進入地點前，上一任主人寄來的信 |
| `events` | 5 個 Event，見下表 |
| `boss` | 頭目（名稱、血量、第幾級出現） |
| `maids` | 修完後加入的女僕：`star5`、`star3_4`、`star1_2` |
| `thieves` | 只放這個地點額外的典型人物 `archetypes_extra`（共用的在 era.json） |

## events（每個 Event）

| 欄位 | 說明 |
|---|---|
| `no`、`date` | 編號、日期 |
| `title` | Event 名稱 `{zh, status}` |
| `altered` | 被斷紋（Rift）竄改後的樣子 `{zh, status}` |
| `prefer` | 偏好屬性：`strength`、`intelligence`、`endurance`（只放後台，不顯示給玩家） |
| `mission_fee` | 任務經費（派女僕的金幣，戰敗不退）；未定為 `null` |
| `risks` | 這個 Event 面臨的風險，也就是女僕要防止的事；只寫描述，不寫數量。女僕打輸時，畫面顯示「女僕失敗了」，再列出這些項目並記入介紹所的戰鬥紀錄；之後打贏標示「已救回」。歷史永遠不會被改變，不使用「歷史被改寫」的說法。每一筆是 `{text{zh, status}, character_ids}`：`text` 一句話描述，`character_ids` 是牽涉到的人物（有人物資料才填） |
| `sources` | 出處清單 `{title, url, note}`；沒有出處的 Event 不能上線 |
| `pages` | 玩家左右滑的頁面：1 `time_place`（時間、地點）、2 `history`（主要人物出場，真實歷史；`characters` 列人物 id，不放斷紋成員）、3 `rift`（斷紋登場、被改成的內容；斷紋成員在玩家讀信時從成員庫抽出，不寫在這裡） |
| `pages[].scene` | 場景圖：`source`（原圖檔名）、`source_url`、`license`、`generated`（ComfyUI 產出的檔名）；需要時加 `reference`（參考圖） |
| `pages[].narrative` | 這一頁的敘述文字 `{zh, status}` |
| `repair_lines` | 修好第 1–5 級時跳出的女僕台詞，5 句，每句 `{zh, status}` |

## 文字的 status

- `null`：還沒寫。
- `draft`：草稿，等 CC 核准。
- `approved`：CC 已核准。
