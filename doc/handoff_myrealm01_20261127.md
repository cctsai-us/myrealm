# 交接：myrealm_01（2026-11-27 16:50）

新 session 先讀：`CLAUDE.md`、`doc/era_model_owner.md`（老闆對時代模型的原話，照時間）、`doc/era_flow.md`（時代流程，交付物）、`doc/admin_managed.md`（要在管理網站管理的東西）、`doc/pose_report.md`（另一個 session 的姿勢報告）。

## 一、時代資料（本能寺）
- 新格式草稿：`/media/cctsai/ai-data-02/cctsai/myrealm/era_work_20261127/honnoji_era_proposed.json`（時代定義）、`honnoji_era_gen.json`（步驟 2 產生的值：50 一般女僕、8 人物女僕、50 Rift）。**repo 的 era.json 還沒換**，DB 也還是舊資料。
- 格式：`id`、`sites[]→events[]`（4 語、media.images 3 張）、`universe{race, maid{list, traits_pool{look, normal[suit], battle_suit[suit]}}, rift{traits_pool, list}, figure[40]{…, maid{level, traits, media}}, weapon}`。面具不在 era 裡（所有時代共用）。
- 規則都在 `doc/era_model_owner.md` 第 1–26 段。

## 二、設定（dev DB，API 寫入並讀回）
- 新增：`level_stat_ranges`、`stamina_initial`(60)、`rift_level_dist`(25/13/7/4/1)、`new_maid_level`、`new_stat_range`([0,20])。
- 修改：`new_maid_prompt`（固定鏡頭、遮腿權重）、`new_maid_negative`（不暴露、地上不要有東西）。
- seed 檔 `script/seed/settings.json` **沒有同步**。

## 三、程式（都沒 commit）
- 產品：`DELETE /admin/maids/{id}`（model/maid.py、controller/maid.py、router/maid.py、helper/maid_files.py、tests/test_asset.py），83 passed；dev 已刪 20 位沒主人的女僕。
- 工具（script/，老闆說 DO THEM NOW 後寫的，未經逐行核准）：`era_gen_values.py`（步驟 2）、`era_gen_media.py`（產圖＋去背）、`era_25d.py`（2.5D＋去背）、`era_rift_mask.py`（Rift 戴面具；`rmbg_only` 模式＝例外，不做 2.5D）。
- `.gitignore` 加了 `backend/data/rift/masks`、`backend/data/eras/*/media`（連到 19 TB 硬碟）。
- `CLAUDE.md` 加了 MVC 規則。

## 四、圖（`backend/data/eras/honnoji_1582/media/` → 19 TB 硬碟）
| 類別 | 狀態 |
|---|---|
| figures/ | 男性人物 32（30 新版；行祐、細川忠興用舊版，待重產）＋人物女僕 16 |
| maids/ | 95/100；007、016、026、034、035 便服（片身替小袖畫成兩人）重產中，log：scratchpad `era_fix/maid_fix2.log` |
| rifts/ | 便服 50（04、05、07、14、16、34、46 不合格；04 改資料後仍露腿）；戴面具版在 scratchpad `era_fix/step6_rift_battle/`（49/50，未檢查完、未放進 media） |
| rift/masks/ | 5 面具＋ views/ 60 張 |
| weapons/、events/ | 空 |
- 全部還沒上傳 S3、沒登錄 asset、era.json 的 media url 還是空的（流程步驟 3 後半、步驟 4 未做）。

## 五、未解決
1. 男性人物、人物女僕的臉都太像（LoRA 不是主因；提案：年齡與臉部特徵加權重）。
2. Rift 04 等露腿；Rift 戴面具 49 張待檢查。
3. 管理網站：設定頁、persona 管理、背景圖放大（1290×2796）都還沒做。
4. 寫進 DB 的程式（era universe、rift_member、maid 的 level/stats/stamina、player_id NOT NULL、移除 dress_code/thieves）都還沒提案。
5. 背景圖 `0001.webp` → `~/Downloads/0001_1290x2796_crop.png`（建議版）。

## 六、18:55 更新
- figures/：男 32（第 8 版：固定鏡頭、年齡臉型體型加權、依 design.height_cm 縮放、同一地平線）＋人物女僕 16（同法），已在 media/figures，Mac persons_v3、figure_maids_v3；老闆尚未認可。
- rifts/：便服 50；戴面具（直接貼 mask_level_N.png，script/era_rift_mask_hd.py paste 模式）35 張我自評可以、但老闆不認可（品質差），雖已放 media/rifts、Mac rifts_v3，全部要重新判斷；不合格 14：01 04 05 13 19 21 22 31 32 34 42 46 47 48（找臉錯位；34 敞胸）。圖在 scratchpad era_fix/step9_rift_paste/。
- 32 位男性人物在 era json 裡沒有自己的 traits；老闆說要由程式把身高等寫進每個人的 traits（未做）。
- 新工具（未 commit、未逐行核准）：script/era_height.py、script/era_rift_mask_hd.py。

## 七、20:25 Rift 面具：全部失敗，老闆叫停
- 試過：Qwen-Edit 整張、只重畫臉（head-crop）、直接貼面具圖、Fusion LoRA、自訓面具 LoRA riftmask_v1（gpu_mgmt job 95cacb35，ai-02/1）。老闆判定都失敗，並說「SOPT TRYING TO HACK」。
- riftmask_v1 測試圖：Mac `~/Downloads/honnoji_era_step3/mask_lora_test/`；問題＝重畫範圍只到鼻子、眼睛仍是人眼、狐面不像。
- 程式（未 commit）：script/era_rift_mask_lora.py、~/dev/lora_train/prep_rift_mask.py；提案 doc/proposal_rift_mask_lora_v001.md。
- 不要再拼湊修補；下一位要先找到業界正式做法並提案。

## 八、21:40 Rift 面具交給 myrealm_03（老闆指示）
- 目前最好的方法：Insert Anything（FLUX.1-Fill-dev＋Redux＋insert-anything LoRA，ComfyUI 節點已裝，只在 ai-02/2 載入；送 kind comfyui_qimage 釘 ai-02/2，老闆選 A）。程式 `script/era_rift_mask_insert.py`（未 commit）。
- 結果：面具設計、光影都對，遮罩外逐像素不變。合格：06 狐面、25 黑面（step15）；03、06、10 在第一版（step12）也好。卡住的是「要重畫的臉部範圍」：
  - FaceSegment 最大塊：笑臉時嘴巴被切開 → 01 只蓋到鼻子。
  - 加入鄰近區塊：把脖子／領口算進來 → 01 面具拉長蓋到頭頂。
  - ComfyUI 內建 MediaPipe（models/detection/mediapipe_face_fp32.safetensors，已下載）：01 含到脖子、06 和 25 找到腰部，不可用。
- 圖：scratchpad `era_fix/step12_insert`、`step13_insert`、`step15_insert`、`mp/`；Mac `~/Downloads/honnoji_era_step3/mask_insert_test/`。
- 老闆說不要再拼湊比例；下一步要找可靠的臉部範圍（例：動漫臉部特徵點模型 hysts/anime-face-detector，有下巴輪廓與眉毛點），先提案。
