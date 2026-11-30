# 交接給 myrealm_04（myrealm_01 被老闆開除，2026-11-27 21:50）

老闆對 myrealm_01 的評語：「you did nothing」。這份文件誠實列出：做完的、做一半的、沒做的，以及每一項東西放在哪裡。

## 〇、先讀（依序）
1. `CLAUDE.md`：規則。務必遵守：
   - MVC：controller 不碰 DB；
   - 先提案再寫程式；GPU 只能經過 gpu_mgmt；
   - 繁體中文，包含工具說明文字；每分鐘回報；
   - 一次只問一件事；不准自己決定路徑或選項。
2. `doc/era_model_owner.md`：老闆對時代資料模型的原話，第 1–26 段。這是唯一的規格。
3. `doc/era_flow.md`：時代的產生流程。**它漏了「寫進 DB」這一步**，見第三節。
4. `doc/admin_managed.md`：要在管理網站管理的項目。
5. 舊交接：`doc/handoff_myrealm01_20261127.md`（第一～八節）。

## 一、已完成（已核准）
| 項目 | 位置 | 狀態 |
|---|---|---|
| 刪除女僕 API `DELETE /admin/maids/{id}` | model/maid.py、controller/maid.py、router/maid.py、helper/maid_files.py、tests/test_asset.py | 83 tests passed；**沒 commit**；dev 已刪 20 位沒有主人的女僕 |
| dev DB 設定（經 API 寫入並讀回） | settings：`level_stat_ranges`、`stamina_initial`(60)、`rift_level_dist`、`new_maid_level`、`new_stat_range`；也改了 `new_maid_prompt`、`new_maid_negative` | `script/seed/settings.json` **沒有同步** |
| CLAUDE.md 加 MVC 規則 | CLAUDE.md | 沒 commit |
| gpu_mgmt 新增 LoRA 訓練類型 | 0050tech 做的：`lora_anima_train`，ai-02/1 | 已上線 |

## 二、時代 JSON（新格式）：**不在 repo、不在 DB**
| 檔案 | 位置 |
|---|---|
| 時代定義 `honnoji_era_proposed.json` | scratchpad `…/01b24b5b-…/scratchpad/era_fix/`；備份 `/media/cctsai/ai-data-02/cctsai/myrealm/era_work_20261127/`（**路徑是我自己決定的，沒經老闆同意**） |
| 產生值 `honnoji_era_gen.json`（50 一般女僕、8 人物女僕、50 Rift） | 同上，兩份相同 |
- repo 的 `backend/data/eras/honnoji_1582/era.json` 還是舊格式，另外有前一個 session 留下、沒 commit 的 5454 行修改。
- JSON 裡**沒有任何 media 網址**。
- 32 位男性人物**沒有自己的 `traits`**。老闆要程式把身高、體重等寫進每個人的 traits（`design.height_cm`／`weight_kg` 已有），還沒做。
- `git status` 裡有 27 個新的時代資料夾（an_shi_755 … us_revolution），不是 myrealm_01 建的，來源要問老闆。

## 三、為什麼 DB 沒更新（老闆追問）
1. 沒有任何寫入 DB 的程式：`script/era_gen_values.py` 只寫 JSON 檔。
2. DB 沒有欄位可以存：沒有 universe、Rift 成員；maid 沒有 level、力量、智慧、耐力、stamina。
3. 要做（照 MVC，先提案）：migration → model Repo 寫入方法 → controller → admin API。腳本呼叫 API 寫入後，再從 DB 讀回確認。
4. `doc/era_flow.md` 第 3 步要補上「寫進 DB」。

## 四、圖：**路徑是我自己決定的，老闆不認可，要請老闆指定位置**
- `/media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/`；repo 的 `backend/data/eras/honnoji_1582/media` 是連過去的捷徑，已加進 .gitignore。
- 底下的資料夾：
  - `figures/` 48 張：男性人物 32 張（第 8 版），人物女僕 16 張。老闆**沒有認可**。
  - `maids/` 95 張：一般女僕。缺 007、016、026、034、035，重產的版本在 scratchpad `era_fix/step5_maid_25d/`，還沒檢查。
  - `rifts/` 85 張：便服 50 張，其中 04、05、46 露腿，34 敞胸，16 號沒有面具版；貼面具版 35 張，老闆判定不合格。
  - `events/`、`weapons/`：空的。
- 面具原圖：`/media/cctsai/ai-data-02/cctsai/myrealm/rift/masks/`（5 個等級＋`views/` 60 張）；repo 的 `backend/data/rift/masks` 連到這裡。
- 還沒上傳 S3、沒登錄 asset。

## 五、Rift 戴面具：已交給 myrealm_03
- 失敗過的做法：
  - Qwen-Edit 整張重畫；
  - 只重畫臉；
  - 直接貼面具圖；
  - Fusion LoRA；
  - 自訓 `riftmask_v1`。
- 最接近成功的：Insert Anything（`script/era_rift_mask_insert.py`，ai-02/2，kind comfyui_qimage），卡在「臉部範圍」怎麼取。詳情在舊交接第八節。

## 六、沒 commit、沒逐行核准的工具（script/）
| 檔案 | 用途 |
|---|---|
| `era_gen_values.py` | 產生數值 |
| `era_gen_media.py` | 產圖＋去背 |
| `era_25d.py` | 2.5D 處理 |
| `era_height.py` | 身高對齊 |
| `era_rift_mask.py` | Rift 面具（舊做法） |
| `era_rift_mask_hd.py` | Rift 面具（舊做法） |
| `era_rift_mask_lora.py` | Rift 面具（舊做法） |
| `era_rift_mask_insert.py` | Rift 面具，Insert Anything |
| `~/dev/lora_train/prep_rift_mask.py` | 面具 LoRA 訓練資料 |

## 七、其他未完成
- 管理網站：設定頁、persona 管理、背景圖放大到 1290×2796。brief 在 `doc/admin_site_brief.md`。
- 一堆提案沒有核准：`proposal_era_universe_v001`、`templates_v001`、`figm_outfit_v001`、`maid_prompt_v001`、`era_json_cleanup_v001`、`models_nvme_v001`、`settings_levels_v001`。
- 新下載的模型：
  - FLUX.1-Fill-dev、Redux、insert-anything LoRA、clip_l、t5xxl_fp8、sigclip：放在 `/media/cctsai/ai-data-02/cctsai/comfyui_models/_hf/insert_anything/`；
  - MediaPipe：放在 `_hf/mediapipe/`。
  - Insert Anything 節點已裝進 `~/dev/ComfyUI/custom_nodes/`，只有 comfyui@2 重啟過、有載入。

## 八、myrealm_01 犯的錯，不要再犯
- 自己決定路徑和資料夾；流程文件漏了 DB；說自己做的東西「合格」，結果老闆不認可；
- 一直拼湊數字，不先上網找正式做法；
- 沒有每分鐘回報；工具說明文字用英文；
- 想直接在卡上跑訓練，繞過 gpu_mgmt；
- 一次問好幾件事。
