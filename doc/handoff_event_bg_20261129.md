# 新 session 交接：event 背景圖（場景插圖）

2026-11-29 myrealm_07 寫。給新開的 session，專門處理 event 背景圖。開工前先讀：
`CLAUDE.md`（老闆規定，全部必守）→ `doc/handoff.md` → 本檔。

## 1. 你是誰、跟誰合作
- 你的名字：請老闆取（例如 myrealm_08），之後跟其他 session 用 SendMessage 溝通。
- 正在動的 session：
  - **myrealm_07**：3D 素體、rift 面具、女僕合照、出圖畫質。
  - **myrealm_05**：API、資料、管理站。正在做「出圖 workflow 存成設定，在系統設定頁讓老闆挑選」。
- 共用檔（`backend/worker/render.py`、`backend/controller/outfit_render.py`、`backend/router/maid.py`、
  `web/apps/admin/src/app/[locale]/assets/page.tsx`）改之前先傳訊息給 05 和 07，改完告訴他們改了哪幾行。

## 2. 資料現況（已核對，11-29）
- 時代資料：`backend/data/eras/honnoji_1582/era.json`（範本 `backend/data/templates/era.json`、
  `backend/data/templates/era/event.json`）。dev DB 存同一份：`GET /api/v1/admin/eras/honnoji_1582/data`。
- 10 個 site，50 個 event，每個 event 3 頁，共 **150 頁**：time_place 50、history 50、rift 50。
- 每一頁的背景欄位 `pages[].scene`：
  `{source, source_url, license, generated, reference: {source, source_url, license, use}}`。
  目前只有 **9 頁**有填值，其餘都是空字串。
- 每個 event 也有 `media: {images: [], videos: []}`，目前全部是空的。
- 圖檔資料夾 `backend/data/eras/honnoji_1582/media/events/` 目前是空的。
- DB 那邊：一頁的圖用 `scene_asset_id`（asset kind = `scene`）加 `scene_crop` 記錄。
  - API：`PUT /admin/events/{event_id}/pages`、`PATCH /admin/events/{id}`、`GET /admin/events/{id}`
    （`backend/router/era.py:196-216`，`backend/controller/era.py`）。
  - 上傳：`POST /admin/assets/upload`，kind 填 `scene`，上傳後直接核准（`backend/controller/asset.py:163`）。
  - 產生的圖：存到本機 → `POST /admin/assets` → API 先傳 S3 再寫 DB（`controller/asset.py:register`），
    做法和女僕圖一樣（參考 `backend/worker/render.py`）。

## 2b. 老闆 Mac 上的場景素材（11-29 核對）：`ms:~/Downloads/my_realm/eras/`
- 共 2.9 GB、810 個檔：png 695、jpg 61、md 30、json 13。
- 每個 event 一個資料夾：`<era>/sites/<site>/<event>/`，裡面有：
  - `original/`：老闆選的實景底圖，p1～p3 = 第 1～3 頁。
  - `output/`：已經產出的場景圖，檔名像 `azuchi_engun_01_center_s1641011_dk2.png`：頁、裁切位置（center、left、right）、seed。
  - `myrealm_scene_cards_<event>_comfyui_v0.01.md`：老闆給生圖 session 的場景卡。內容包括：要做什麼、每頁內容、來源與 Wikimedia 網址、輸出規格（1290×2796，上下各約 250 px 會被蓋住，下方 1/3 留給疊字，每頁出置中、偏左、偏右 3 版）、生圖做法（img2img denoise 從 0.45 開始試）、正面與負面提示詞。
  - 部分資料夾還有 `IMAGE_ISSUES.md`（例如 01_azuchi/azuchi_engun）。
- 本能寺 honnoji_1582：
  - 01_azuchi～04_atago 各 5 個 event，共 20 個，產出 646 張。
  - azuchi_ieyasu、azuchi_sokenji、sakamoto_unryo 只有底圖和場景卡，還沒有產出。
  - kameyama 有 4 個 event 資料夾是空的。
  - 05～10 的 site 資料夾裡都還沒有 event。
- 三國 sanguo：`sanguo_208_era.json`（11-29 10:12），changan_dongzhuo、changban_escape 只有底圖和場景卡，還沒有產出。
- Mac 上的 `honnoji_1582/era.json` 是 11-26 的舊版；最新的是 repo 裡那份和 dev DB。
- **先讀場景卡和 IMAGE_ISSUES.md**；做法、規格、提示詞都照場景卡，不要自己另外寫。

## 3. 一定要先問老闆的（不要自己決定）
1. 「處理 event 背景」具體要做什麼：
   - 從零產生？
   - 用 `scene.reference`（參考圖）改畫？
   - 還是把已有來源的圖整理、裁切、登錄？
2. 150 頁每頁都要一張，還是每個 event 一張？三種頁（time_place、history、rift）要用同一張還是各一張？
3. 尺寸和比例。女僕和合照用的是 832×1216、864×1536 直式；背景要多大？
4. 背景是否也適用 11-29 新規定「每張圖都要用 3D 模型控制」？
   - 這條規定的原話是針對角色。
   - 背景裡有人物的話，人物只能用男女素體控制。
5. 背景圖的提示詞從哪裡來？資料裡現在只有 title、altered，各 4 種語言；narrative 都是空的。
   **不可以自己寫內容**，見第 4 節的「不編資料」。

## 4. 這個工作特別要注意的老闆規定（詳見 CLAUDE.md 與記憶）
- **GPU**：只能透過 gpu_mgmt。卡的分配：
  - Qwen-Edit：ai-02/0
  - Anima：ai-02/1、ai-02/2
  - 圖片生成：ai-02/3
- **可商用的模型**只有 Qwen-Image-2512、Z-Image-Turbo、Qwen-Image-Edit-2511（含 Lightning）。授權由老闆判斷，報告裡不要下授權結論。
- **不編資料**：
  - 提示詞、地點描述、時代考證只能取自現有資料，或老闆給的內容；沒有來源就留空並回報。
  - `scene.source`、`source_url`、`license` 一定要有真的出處。
- **不寫死**：數值和文字放 JSON、DB 或設定，管理站上可以改。名稱一律 4 種語言（en、ja、zh_tw、zh_cn）。
- **era.json 是範本**：修正要改在程式或 schema，不要只改某一個 era 的資料；不要改 `backend/data/templates/`。
- **每張生成的圖都要保留**：不刪、不退回別人的圖。看過全尺寸再送到老闆 Mac（`scp -q -o BatchMode=yes <檔> 'ms:~/Downloads/'`）。
- **先提案再動手**：先給檔案清單 → 老闆說可以 → 再給完整程式、每行加註解 → 老闆說可以 → 才動手。commit 只在老闆說要的時候。
- **全年齡分級**：不能有血腥或性暗示。
- **回覆規則**：一律繁體中文（台灣用語），包括工具呼叫之間的每一行說明。回覆最多 40 行。長時間的工作每分鐘回報一次進度。

## 5. 可以參考的現有程式
- 出圖範本：`backend/data/templates/render/*.json`。
- worker 的出圖流程：`backend/worker/render.py`（存檔、.json 紀錄、登錄素材、S3）。
- 管理站：05 把素材頁分成「女僕產生」和「自訂素材」兩個分頁（`?tab=shots`）。戰鬥場景圖會放在「自訂素材」；背景圖要放在哪一頁，請老闆決定。
