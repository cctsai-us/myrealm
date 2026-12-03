# 時代內容的完整流程（以本能寺 honnoji_1582 為例）

v0.01 · 2026-12-01 · myrealm_08 整理（老闆 12-01 要求：換一個時代時照這份重做一遍）

所有寫入都走 admin API（`https://mymaid-admin-dev1.yoii.ai/api/v1/admin`）。API 一律先寫 repo 的
`backend/data/eras/<code>/era.json`，再寫 DB。不要手改 era.json，也不要用 `PUT /eras/{code}/data`：它只寫 DB，會讓兩邊不一致。

## 0. 每個時代都要符合的規則（老闆定的）

| 規則 | 內容 | 定的時間 |
|---|---|---|
| 4 種語言 | 名字、敘述、外貌、服裝、信都要有 `{en, ja, zh_tw, zh_cn}`；zh_cn 用 opencc `tw2s` 從 zh_tw 轉 | 11-28 |
| 不編資料 | 只用現有來源、史料或老闆／Meshy 給的內容；沒有依據的要標出來，由老闆決定 | 11-28 |
| 每頁人物 | 第 1、2 頁各至少 1 位人物；第 3 頁只放 rift，不放人物；同一位人物在一個事件裡只出現一頁 | 11-30、12-01 |
| 人物不夠 | 人物表裡找不到合適的人時，可以放人物女僕 | 12-01 |
| 場景圖 | 不放人和動物；不放文字；不放現代物品；明亮，不能暗；每個事件最多一頁有火；不用女僕 LoRA | 11-29、11-30 |
| 場景尺寸 | 9:16，1440×2560 | 11-29 |
| 信 | 每個事件一封；標題、正文、署名三行；正文寫出危險和後果、請求幫忙；4 種語言正文都 ≤50 字 | 11-29、11-30 |
| 偏好屬性 | 每個事件一個：智力、耐力、力量，依 rift 任務的性質決定 | 12-01 |
| 送審 | 事件要 3 頁都有場景圖、有信、第 1、2 頁有人物、第 3 頁有 rift，才算「待審」 | 12-01 |
| 圖組 | 男性人物 3 格；女僕 17 格；rift 14 格 × (不戴面具 1 套 + Lv.1–5 各 1 套) | 12-01 |
| 套數 | 人物、人物女僕只產 1 套；一般女僕和 rift 產 X 套，X 是設定 `era_image_sets` | 11-30 |
| 鞋子 | 所有人物一律穿鞋，不能赤腳 | 12-01 |

## 1. 時代、地點、事件、每頁敘述

- **輸入**：Mac 的 `~/Downloads/my_realm/eras/<code>/`，同步到 ai-02 的 `/media/cctsai/ai-data-02/cctsai/myrealm/mac_sync/eras/<code>/`。
- **做法**：時代列表頁該時代那一列的「匯入」（`POST /eras/{code}/import`，只匯入這一個時代）。
- **檢查**：每個事件 3 頁（time_place、history、rift），每頁都有 zh_tw 敘述。三國目前只有 15 個事件有敘述，其他 85 個要先補。

## 2. 女僕、rift、人物女僕的數值

- **程式**：`script/era_gen_values.py`。會產生 50 位一般女僕、50 個 rift、人物女僕的外貌、能力值、武器、性格、名字。
- **性格類型**：從 `backend/data/global/personas/{maid,rift}.json` 依性別隨機抽，寫進每個角色的 `persona`。rift 的類型就是 `persona.id`，例如 `rift_m_02` 是男・打手型。
- **非時代女僕**：同一支程式也產 `universe.starter.list`（人數＝設定 `era_starter_maids`，預設 20），不配事件；新玩家第一次進這個時代時分 5 位（05 做）。
- **配事件**：同一支程式把每位一般女僕、每個 rift 隨機配到一個事件（一個事件一位）；rift 的等級照設定 `rift_level_dist`。已經配好的保留（老闆 12-01：越少人工越好）。
- **注意**：這支程式直接寫 repo 的 era.json，跑完要按時代列表頁該時代那一列的「匯入」（`POST /eras/{code}/import`）同步到 DB。先拿複本試跑比對。
- **檢查**：角色頁（時代列表的「角色」按鈕）四個分頁的數量都對。

## 3. 男性人物的外貌

- **規則**：14 個欄位都要 4 種語言；原有的 zh_tw 照原文保留，只補空欄和翻譯。
- **空欄怎麼補**：
  - 瞳色寫深褐近黑。
  - 剃髮的人髮質寫剃髮、髮色寫無頭髮；其他人寫黑色直髮，年長的寫黑髮夾灰白。
  - 痣沒有記載就寫「無」。
  - 眉、膚色、鬍子沒有個人史料，照身分推（武將、文人、公家）。
- **寫入**：`PATCH /eras/{code}/nodes/{figure_id}`，body 是 `{"traits": {"look": {"female": {}, "male": {...}}}}`。
- **新增人物**：`POST /eras/{code}/figures`。人物表沒有的人，要老闆同意才加。本能寺的毛利三人就是這樣加的：先出 Meshy 問題，問齊全部欄位。

## 4. 人物和人物女僕的服裝

- **做法**：我出 Meshy 問題，老闆貼回答案，我翻成日文和繁中，簡中用 opencc 轉。
- **問題要寫明**：時代和年月、每人的身分；只寫服裝；60 字內；由內到外；家紋；腰間和腳上；兩腳都要穿鞋；長到腳踝；沒有史料的細節標 `(no source)`。
- **寫入**：
  - 男性人物：`traits.normal = {"suit": false, "inner": {4 種語言}}`。
  - 人物女僕：`maid.traits.normal`，格式相同。
- **寫入前要清掉**：`(no source)` 標記、明顯的錯字、不適合一般分級的字眼。改了哪幾處要回報老闆。
- **外貌和服裝要一致**：例如外貌寫戴烏帽子，服裝就不能寫剃月代。

## 5. rift 的戰鬥服

- **做法**：出 Meshy 問題，請它設計男女各 6 套套裝，每套有 `id`、`inner`，並寫出適合哪些類型。
- **寫入套裝清單**：`PUT /eras/{code}/pools/rift/{male|female}/battle_suit`，body 是 `[{id, inner}, ...]`。
- **指定給每個 rift**：依類型一型一套（老闆 12-01：「依角色類型」）。用 `PATCH /eras/{code}/nodes/{rift_id}` 改 `traits.battle_suit = {"suit": true, "id": ...}`。
- 本能寺的對應：打手型 heavy_iron_smasher、策士型 sohei_renegade_iron、小丑型 ashigaru_scout_dark、盜賊型 shinobi_night_runner、魅惑型 courtesan_shadow_silk、潛入型 onna_bushi_infiltrator、狂信型 zealot_ascetic_striker、傭兵型 roving_mercenary_brigandine。

## 6. 每頁的人物

- **做法**：依每頁敘述和史實，從人物表挑人，每頁附一句依據；沒有史料的標 ★，交給老闆看。
- **寫入**：`PATCH /eras/{code}/nodes/{page_id}`，body 是 `{"figure_ids": [...]}`。
- **檢查**：每個事件第 1、2 頁都有人、第 3 頁沒人、沒有重複。人物表找不到的人列給老闆，不自己加。

## 7. 信和偏好屬性

- **信**：署名是劇情裡的受害者，例如「龜山城的汲水人」。正文 4 種語言都 ≤50 字。寫入 `PATCH /eras/{code}/nodes/{event_id}`，body 是 `{"letter": {en, ja, zh_tw, zh_cn, "status": "draft"}}`。
- **偏好屬性**：抓人、拆穿 → 智力；滅火、修補、護送 → 耐力；打倒、拉回、追上 → 力量。寫入 `{"prefer": "intelligence|endurance|strength"}`。
- **注意**：3 頁的圖都已核准的事件，一寫進信就會自動「發布」。

## 8. 場景底圖

- **來源**：Mac 每個事件資料夾的場景卡（`*scene_cards*.md`）和 `pages.json`，裡面有每頁 Commons 照片的 `original_url`。
- **下載**：`python -I script/scene_cards/fetch_originals.py <mac_sync 時代資料夾>/sites`。照 Commons 規則：一次一張、每張間隔 2 秒、遇到 429 照 Retry-After 等；比需要大的照片抓縮圖版（至少 3840 寬、2600 高），不抓原圖。不用代理 IP。存到事件資料夾的 `original/`。
- **匯入**：`script/scene_cards/import_cards.py <mac_sync 時代資料夾> <ASSET_ROOT> --era <code> --api <admin api> [--card 資料夾=v0.0N] [--apply]`。先不加 `--apply` 試跑。已經匯入的頁會跳過。
- **沒有場景卡的事件**：要我找照片、寫場景卡，例如本能寺的「翻越老之坂」。

## 9. 場景圖

- **排入**：`POST /eras/{code}/events/{event_id}/regen`，body 是 `{"page_ids": [...]}`，不帶就是 3 頁都產。
- **worker**：`SCENE_HOLD=1` 跑 `backend` 的 `python -m worker.scene --once`。產出的圖先暫存、不登記。
- **檢查**：每張看原尺寸，照第 0 節的場景規則逐條看。常見問題：人、玻璃、現代欄杆、柏油路、浪板鐵皮、壁燈、旗子上的字、天空全白、太暗。
- **合格**：登記 `POST /eras/{code}/pages/{page_id}/scene`，body 是 `{"path": ...}`，登記後狀態是待審。
- **不合格**：用 `script/scene_cards/fix_regen.py <era> <event_id> "<page_id>=<修正句>" ...`，在那頁的 `scene.edit` 後面補一句修正，例如「No lamp or light fixture on the wall」，再重排。圖一律保留，不刪。

## 10. 角色圖

- **在哪**：角色頁 → 人物／女僕／Rift 分頁 →「這一頁全部產」，或每位角色的「全部產」。
- **一般女僕和 rift**：先進套數列表，「開啟」某一套再產；需要時可以按「＋新增一套」。
- **進度**：頁面上方顯示「產圖中：n／N 位完成，預估還要 X 分鐘」。
- **審核**：點小圖開大圖，核准或退回（退回要填原因）。
- **產圖 API**（07 負責）：`POST /eras/{code}/characters/{id}/render`，body 是 `{"slots": [...]|["all"], "set": k}`。

## 11. 審核與發布

- **地點頁**：每個事件有 3 列 × 4 欄的格子（圖、人物、Rift、信），綠底是齊了、紅底是缺；全綠就是「待審」。
- **時代頁**：每個地點顯示草稿、待審、已發布、已下架各幾個事件。
- **事件頁**：審每頁的圖；信和每頁的圖都核准後自動發布；也可以手動發布或下架。

## 12. 本能寺目前的狀態（12-01）

- 50 個事件都有信、偏好屬性；每頁的人物都排好了。
- 有 147 頁有底圖，只剩「翻越老之坂」沒有場景卡。
- 場景圖正在產、逐張檢查中。
- 43 位人物、58 位女僕、50 個 rift 的外貌和服裝都齊；角色圖由老闆在角色頁產。
