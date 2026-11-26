# eras：時代 → 地點 → 史實

三層的英文名稱（CC 2026-11-26 決定）：**era**（時代）→ **site**（地點）→ **event**（史實）。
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

時代只用來規劃，玩家在遊戲裡看不到（企劃書「地點的推進」）。

## era.json

| 欄位 | 說明 |
|---|---|
| `id`、`no`、`region`、`name`、`year`、`summary`、`women` | 同上 |
| `sites` | 這個時代的地點代號，依時間順序 |
| `race` | 這個時代的人種：`region` 與允許的膚色／髮色／眼色 `allow`、負面提示 `negative`（竊賊與路人都照這裡） |
| `dress_code` | 穿著規範：男女可穿的衣物、`rule`、禁止項目 `forbidden`、負面提示 `negative`；所有人物的 prompt 都自動套用 |
| `battle_suits` | 女僕在這個時代的戰鬥服 `{id, zh, en, for, weight}` |
| `weapon_pool` | 這個時代可撿、可練的武器 `{id, zh, en, stat, users[maid/bandit], weight, bonus}`；地點決定後女僕從這裡隨機拿 1 把，竊賊產生時也從這裡抽 |
| `special_move_pool` | 這個時代能學的必殺技（預設空） |

## site.json（每個地點）

| 欄位 | 說明 |
|---|---|
| `id`、`no` | 地點代號與編號（第一個時代 1–10） |
| `name` | 地點名稱 `{zh, en}` |
| `era` | 所屬時代：`{id, zh, year}` |
| `date` | 舊曆日期 `{calendar, from, to}` |
| `region` | 地區代號，決定竊賊的人種（對應 `rift/templates/thief_traits.json` 的 `region`） |
| `summary` | 一句話的地點摘要 |
| `letter` | 進入地點前，上一任主人寄來的信 |
| `events` | 5 個史實，見下表 |
| `boss` | 頭目（名稱、血量、第幾級出現） |
| `maids` | 修完後加入的女僕：`star5`、`star3_4`、`star1_2` |
| `thieves` | 這個地點的竊賊：`archetypes`（典型人物）、`outfit_pool`（顏色、髮型、頭部、手上東西、鞋） |

## events（每個史實）

| 欄位 | 說明 |
|---|---|
| `no`、`title`、`date` | 編號、史實名稱、日期 |
| `altered` | 被時間竊賊竄改後的樣子 |
| `prefer` | 偏好屬性：`strength`、`intelligence`、`endurance` |
| `pages` | 玩家左右滑的頁面：1 `time_place`（時間、地點）、2 `history`（主要人物出場，真實歷史；`characters` 列人物 id）、3 `thief`（時間竊賊登場、被改成的內容） |
| `pages[].scene` | 這一頁的場景圖檔名 |
| `pages[].narrative` | 這一頁的敘述文字 `{zh}` |
| `repair_lines` | 修好第 1–5 級時跳出的女僕台詞，5 句 |
