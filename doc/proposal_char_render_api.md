# 提案（第 1 步：檔案樹）：從 game.era.data 產生角色圖的 API（myrealm_05，2026-11-29，等老闆 OK）
老闆：「和 07 一起，只透過 API 測 4 項」：1) 不屬於 era 的隨機女僕（制服＋便服）2) era 一般女僕 3) Rift 4) 人物與人物女僕。
老闆 §36：「pool 讀資料，例如 rift #15，產生 N 張不同的圖放進 pool」。分工：05 修 API／資料，07 出圖與畫質（gpu_mgmt、2.5D、Rift 面具 3D）。

## 現況（2026-11-29 實查）
| 項 | 端點 | 狀態 | 原因（檔案:行） |
|---|---|---|---|
| 1 | POST /api/v1/admin/maids/new | 壞 | `script/personas/gen_personas.py:37` load("personas.json") 在 templates/*/ 找不到（已搬到 data/archive/templates/maid_personas.json）；也只有制服 |
| 2 | POST /api/v1/admin/eras/{code}/maids | 壞 | `backend/controller/outfit_render.py:98-185` 讀 repo 舊格式 outfit／maids／figures，新格式回 409 |
| 3 | — | 沒有 | Rift 沒有出圖 API |
| 4 | — | 沒有 | 人物沒有；人物女僕原本走第 2 項 |

## 新的做法（2、3、4 項共用一個端點）
`POST /api/v1/admin/eras/{code}/render`
帶：`{"who": "maid|figure|figure_maid|rift", "ids": ["tYrnuBwtPBBA"], "outfit": "normal|battle_suit", "level": 1-5（只有 rift battle_suit）, "n": 4}`
1. controller 用 `EraRepo.by_code` 讀 DB 的 `game.era.data`（不讀 repo 檔）。
2. 照 id 找角色，外觀代碼 → `backend/data/global/traits.json` 選項的 `en`；服裝 → 該時代 traits_pool 那一套的 `inner`。
   例：小春 tYrnuBwtPBBA：look.height=short → "short"…；normal {suit:true, id:"ama"} → traits_pool.female.normal 裡 ama 的 inner。
3. 每張圖一個 job 進現有 Redis 佇列 `render:outfit`，kind＝`era_char`，帶 {era, who, id, outfit, level, prompt}。
4. `backend/worker/render.py` 出圖（07 定 graph 與卡），存 ai-02 → S3 → 註冊 asset（沿用 controller/asset.register）。
5. worker 再打 `POST /api/v1/admin/eras/{code}/media` 把圖加進該角色的 `media.<outfit>.images`（Rift battle_suit：`media.battle_suit."<level>".images`），寫回 game.era.data。

## 檔案樹
| # | 檔案 | 新／改 | 做什麼 |
|---|---|---|---|
| 1 | `/home/cctsai/dev/myrealm/backend/controller/char_render.py` | 新 | 讀 era.data、組提示詞、進佇列；加圖到 media |
| 2 | `/home/cctsai/dev/myrealm/backend/router/era.py` | 改 | 加 POST /eras/{code}/render、POST /eras/{code}/media |
| 3 | `/home/cctsai/dev/myrealm/backend/worker/render.py` | 改 | 加 kind era_char（graph 由 07 提供） |
| 4 | `/home/cctsai/dev/myrealm/backend/model/era.py` | 改 | EraRepo 加 set_data（只在 model 裡 commit） |
| 5 | `/home/cctsai/dev/myrealm/backend/model/asset.py` ＋ migration 0026 | 改／新 | asset 現在一定要 maid_id 或 outfit_id（controller/asset.py:85）；era 角色不是 game.maid，要加 era_code＋char_id 欄位 |
| 6 | 管理網站設定 `era_char_prompt`、`era_char_negative` | 新增設定 | 提示詞不寫死在程式；記進 doc/admin_managed.md |
第 1 項（不屬於 era 的隨機女僕）另外處理，見下面待決。

## 待決（一次問一個）
- A. 第 1 項的制服、便服資料要從哪裡來？現在新格式裡沒有「不屬於 era」的服裝池。
- B. 人物的 look 是中文描述文字（例：濃姬 face＝「細長的瓜子臉」），不是代碼；提示詞要英文。
- C. Rift 面具（07 的 3D glb 流程）接在 battle_suit 的哪一步。

## 07 回覆（2026-11-29，只有事實，選哪個由老闆決定）
- 一般女僕／人物女僕 txt2img：`backend/data/templates/render/new_maid.json`（Anima＋LoRA mymaid25d_anima_c_e3 0.5，832×1216，30 步，cfg 4）；`worker/render.py:67` new_maid_graph、`:87` gpu_mgmt comfyui_image（沒有釘卡；規則 anima→ai-02/1|2）。
- 現有 `backend/data/eras/honnoji_1582/media/maids`、`rifts` 的 *_normal.png 內嵌的是 2.5D pass（img2img denoise 0.55），底圖看不出來。
- Rift battle_suit（3D 流程）要帶：rift id、gender、面具等級（media.battle_suit 的 key "1"–"5"）、該 rift 的 normal 圖（所以要先有 normal）。
  步驟：① gpu_mgmt pyscript blender（ai-02/3）`script/rift_3d_render.py` 渲染面具正面 ② comfyui_edit（ai-02/0）戴面具 ③ 2.5D（`script/rift_3d_25d.py`）。
  glb：`/media/cctsai/ai-data-02/cctsai/dl_untrusted/rig_prep/owner_edit/{female,male}_mask_lv{1-4}_rigged.glb`，Lv.5 在 `owner_edit/lv5_0735/`；性別×等級對照表放哪裡要老闆定。
  ② 的提示詞 rift_3d.qwen_prompt_generic_try 還是 TEST ONLY、未核准。姿勢不在這次 API。
