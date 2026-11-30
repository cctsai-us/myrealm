# 提案：產圖流程的檔案結構（2026-11-26）

依據：`doc/proposal_figure_gen.md`（策略 v2）。這份只列新增和修改的檔案，以及各自負責什麼。
CC 同意之後，再提出完整程式碼，每一行都加註解。面具圖由另一個 session 產生，這裡只預留位置。

## 一、資料表（migration `0016_figure_gen.py`；0015 已用在 S3 欄位）
id 一律 uuid7，時間一律 bigint 毫秒。

| 表 | 新／改 | 欄位重點 |
|---|---|---|
| `game.trait_option` | 新 | scope（maid／rift）、key（hair_color…）、code、zh、en、data（身高範圍等）、weight；同一個 scope+key+code 只有一筆 |
| `game.item` | 新 | kind（weapon／battle_suit）、era_id（可空）、code、name{zh_tw, zh_cn, en, ja}、stat、bonus、users、weight |
| `game.archetype` | 新 | era_id、scope（rift／maid）、code、zh、weight、各項可用選項（存 trait_option 的 uuid） |
| `game.rift_level` | 新 | code（blank…oni）、rank、name、mask_prompt、mask_asset_id、四項屬性範圍、weight |
| `game.rift_member` | 新 | era_id（可空）、level_id、archetype_id（可空）、traits（key → trait_option uuid）、prompt、seed、status、unmasked_asset_id、unmasked_url（第 1 段：沒戴面具）、image_asset_id、image_url（第 2 段：戴面具）|
| `game.render_job` | 新 | kind、對象（maid_id 或 rift_member_id）、inputs（圖裡所有東西的 uuid）、prompt、negative、seed、workflow、gpu_job_id、status、error、asset_id |
| `game.maid` | 改 | 加 kind（persona／commoner／famous）、era_id（可空）、famous_code、status、image_asset_id、image_url（武器不放這裡，見 player_era_weapon）；一般百姓、名人沒有人格，人格相關欄位改成可空 |
| `game.player_era_weapon` | 新 | player_id、player_maid_id、era_id、item_id、hold_asset_id、hold_url、fight_asset_id、fight_url、status；同一位玩家的同一位女僕在同一個時代只有一筆（unique player_maid_id + era_id）；只有這位玩家看得到、用得到 |
| `game.rift_era_weapon` | 新 | rift_member_id、era_id、item_id、hold_asset_id、hold_url、fight_asset_id、fight_url、status；同一位成員在同一個時代只有一筆（unique rift_member_id + era_id） |
| `game.era` | 改 | 加 race、dress_code（時代屬性，放同一張表） |
| `game.asset` | 改 | 加 render_job_id、rift_member_id、ids（同檔名 JSON 的內容）；kind 加 mask、rift_unmasked、rift_member、weapon_hold、battle_pose、pose。storage、s3_key、s3_at 已在 0015 加好 |

**狀態**：pending（待產圖）→ generated（已產圖）→ approved（已核准）／rejected（退回）／disabled（停用）。定義寫在 levels.json。

## 二、檔案
```
backend/
├─ data/
│  ├─ figures/rift/templates/
│  │  ├─ levels.json            新：5 個等級（面具提示詞、mask_image、屬性範圍、權重）＋狀態定義；從 traits.json 的 level 搬來
│  │  └─ traits.json            改：拿掉 level（搬到 levels.json）
│  ├─ figures/rift/masks/       新：5 張面具原稿（另一個 session 產生）
│  ├─ eras/honnoji_1582/era.json 改：加 maids{commoner, famous[]}；famous 每位一個代號＋完整人物屬性（內容由別的 session 填）
│  ├─ eras/README.md            改：寫明 maids、levels 的格式
│  └─ templates/render/
│     ├─ new_maid.json          不變：Anima + LoRA
│     ├─ outfit_edit.json       不變：Qwen-Image-Edit
│     ├─ rift_person.json       新：斷紋成員第 1 段（產人）
│     ├─ rift_mask.json         新：斷紋成員第 2 段（戴面具，image 2 = 面具圖）
│     └─ pose.json              新：戰鬥姿勢／新姿勢（等美術 session 驗證過的流程圖）
├─ migrations/versions/0016_figure_gen.py   新：上面那些表
├─ model/
│  ├─ figure.py                 新：TraitOption、Item、Archetype、RiftLevel、RiftMember、RenderJob
│  ├─ maid.py                   改：Maid 加新欄位
│  ├─ era.py                    改：Era 加 race、dress_code
│  └─ asset.py                  改：Asset 加 render_job_id、rift_member_id、ids
├─ provider/
│  ├─ file_store.py             已完成（S3，11-26）
│  └─ gpu_mgmt.py               已完成（fetch(url)、中途連不上不重送，11-26）
├─ helper/
│  ├─ figure_files.py           新：女僕和斷紋成員的 json 檔（取代 maid_files.py，路徑 figures/maids/、figures/rift/members/）
│  └─ figure_cache.py           新：Redis 快取（女僕、成員、等級）；照 DB → json → Redis 的順序寫入
├─ controller/
│  ├─ catalog.py                新：匯入特徵選項、物品、典型人物、等級、名人；發 uuid7，代號換成 uuid
│  ├─ figure_gen.py             新：產生女僕（三種）和斷紋成員：先建列（pending），選特徵，建產圖工作
│  ├─ render_job.py             新：建產圖工作（七種）、查狀態、核准／退回；取代 outfit_render.py
│  └─ outfit_render.py          刪：併入 render_job.py
├─ router/figure.py             新：下面的 API
├─ worker/render.py             改：通用流程：gpu_mgmt → 下載 → 存 ai-02 ＋ JSON → S3 → DB → json → Redis
└─ tests/test_figure_gen.py     新：用假的 gpu_mgmt 和拋棄式 DB 測完整流程
script/seed_modules.py          改：種子資料呼叫匯入 API
web/apps/admin/src/app/[locale]/
├─ maids/page.tsx               改：產生按鈕分三種（人格組／百姓／名人），可選時代
└─ rift/page.tsx                新：斷紋成員：選等級、數量、時代 → 產生；列表、審核
```

## 三、API（全部要 X-Admin-Key）
| 方法 | 路徑 | 做什麼 |
|---|---|---|
| POST | `/admin/catalog/import` | 讀 traits、levels、era.json → 寫入表（發 uuid7）；重跑只更新、不重發 id |
| POST | `/admin/maids/generate` | {kind: persona／commoner／famous, era_code?, count, famous_code?, traits?{key: trait_option uuid}} → 回傳新建的 maid uuid 和工作 uuid |
| POST | `/admin/rift/generate` | {level_id, count, era_code?, archetype_id?, traits?} → 回傳 member uuid 和工作 uuid |
| POST | `/admin/render` | {kind: outfit_text／outfit_upload／battle_pose／pose, maid_id, item_id?, upload_asset_id?, pose_id?} |
| GET | `/admin/render/jobs` | 工作列表與狀態 |
| POST | `/admin/render/jobs/{id}/review` | {approve: true／false, note?} → 角色狀態改成 approved／rejected，依序寫入 DB → json → Redis |

## 四、一個工作的完整流程（worker）
1. 從 Redis 佇列拿工作 id，再到 DB 讀工作內容；DB 的狀態改成 running。
2. 照工作種類組流程圖，送 gpu_mgmt，等結果；用 `url` 下載 PNG。
3. 存到 ai-02：`ASSET_ROOT/figures/<maids|rift/members>/<對象 uuid>/<asset uuid>.png`，旁邊寫同檔名的 `.json`。
4. 上傳 S3：圖和 JSON 用同一個 key。S3 沒設定時跳過，storage 記為 local。
5. 寫入：
   1. DB：建資產列，角色的 image_url 和 status 改成 generated，工作狀態改成 done。
   2. json：`figures/.../<uuid>/maid.json`（或 member.json）。
   3. Redis：角色快取。
6. 斷紋成員是兩段，兩張圖都保留、都拿得回來：
   1. 第 1 段（沒戴面具）：存成 `<asset uuid>.png` ＋ JSON，資產種類 rift_unmasked；寫入 unmasked_asset_id、unmasked_url，依序 DB → json → Redis。
   2. 自動排第 2 段（戴面具，輸入就是第 1 段那張）：資產種類 rift_member；寫入 image_asset_id、image_url。
   3. 兩段都完成才算 generated。第 2 段的 JSON 記第 1 段的 asset uuid。
   4. API 和後台列表同時回傳兩張的網址；審核時兩張一起看。

## 五、驗證
1. 在拋棄式 DB 跑全部測試，假的 gpu_mgmt 回傳圖。逐一檢查：
   - DB 的每個欄位。
   - 同檔名 JSON 裡的每個 uuid。
   - json 檔。
   - Redis 快取。
2. 在 dev 實際操作：
   - 產 1 組人格女僕、1 位百姓女僕、1 位名人（等 era.json 有內容）、2 位白面成員（每位都核對沒戴面具和戴面具兩張）。
   - 換一次服裝。
   - 每一筆都從 DB、json、Redis 讀回核對，並在後台用 dev 網域看到圖。

## 六、女僕在一個時代的武器（CC 11-26 新增）
1. 玩家第一次進入某個時代的任何史實 → `POST /api/v1/events/{event_id}/enter`：找出史實所屬的時代；玩家的每位女僕在這個時代還沒有武器的，從該時代 weapon_pool（users 含 maid）依 weight 隨機抽一把，寫入 player_era_weapon，依序 DB → json → Redis。
2. 之後同一位玩家在同一個時代的任何地點、任何史實，都沿用這把武器和它的兩張圖，不再抽、不再產。
3. 一組 = player_id + era_id + item_id + maid_id（CC 11-26）。別的玩家抽到同一位女僕、同一把武器，是另一組，另外產自己的兩張圖。每一組只屬於它的玩家：圖存在玩家自己的資料夾 `ASSET_ROOT/players/<player uuid>/maids/<player_maid uuid>/<era code>/`，API 只回給本人，別的玩家看不到、用不到。
4. 抽到武器就排兩個產圖工作（武器是 game.item 的 uuid）：
   1. `weapon_hold`：拿著這把武器站立。
   2. `battle_pose`：拿著這把武器的戰鬥姿勢。
   兩張都完成，status 才改成 generated。
5. 斷紋成員同一套：成員第一次出現在某個時代（自己的時代，或沒有時代的預設成員被用到某個時代），從該時代 weapon_pool（users 含 bandit）依 weight 隨機抽一把，寫入 rift_era_weapon；之後這位成員在這個時代的任何地點、任何史實都沿用這把武器和它的兩張圖。
   - 圖的順序：產人（沒戴面具）→ 戴面具 → 戴面具拿武器站立 → 戴面具戰鬥姿勢，四張都保留；後兩張每個時代一組。
   - 路徑：`ASSET_ROOT/figures/rift/members/<成員 uuid>/<時代代號>/`。
6. 前提：拿武器站立、戰鬥姿勢的流程圖要先由美術 session 驗證過（武器剪貼、鎖住不重畫、2.5D）。
