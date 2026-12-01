# 場景圖（Event 每一頁的背景圖）統一規則

老闆 2026-11-29 定案（myrealm_08 整理）。所有時代、所有 Event 都照這份規則；舊的場景卡和 `script/scene_cards/` 裡各 Event 的腳本，
是照舊規格（1290×2796、每頁 3 版）寫的，凡是和這份規則不同的地方，一律以這份為準。

用詞：一頁 = Event 的一頁（time_place、history、rift）；scene = 這一頁的背景圖，資料在 era.json 的 `pages[].scene`。

## A. 輸出
1. 一頁一張，9:16，1440×2560，PNG。存到 `ASSET_ROOT/scenes/<era>/<event_id>/<page_id>_<job id 後 8 碼>_s<seed>.png`（每次產的都是新檔，已存在就不寫），旁邊放同名 `.json` 紀錄
   （底圖、每一步的 gpu_mgmt job id、seed、實際用的提示詞、workflow 與 config）。
2. 不再出偏左、偏右版，也不再每頁 4 選 1；老闆在管理站的 Event 頁核准或退回。
3. 重要內容放在畫面中間；下方約 1/3 要壓暗、構圖簡單，用來疊字。
4. 不能有人物、文字、標誌、浮水印；全年齡分級，不能有血腥或性暗示。
   - 老闆 11-30：場景圖裡不能有任何人或動物。人物（figure）不畫進場景圖，由 era.json 記錄後疊在場景上顯示。
   - 老闆 11-30：火可以有，但一個 Event 最多一頁有火。

## B. 流程（每頁固定同一套，每一步都走 gpu_mgmt）
5. 底圖（`scene.base_asset_id`）先從中間裁成 9:16，再縮到 Anima 的輸入大小。
6. Qwen-Edit：用共用的清理指示，加上這頁的 `scene.edit`，拿掉現代物品和人物，保持構圖。
7. Anima img2img 做 2.5D（老闆 11-30：場景圖不用女僕 LoRA mymaid25d，它會畫出人）：`denoise` 用這頁的 `scene.denoise`，沒有就用預設值。
8. RealESRGAN x4 放大後縮成 1440×2560，再做下方壓暗。
9. 透過 API（`POST /eras/{code}/pages/{page_id}/scene`）登錄，狀態是「待審」；退回要寫原因；
   按「重新產生」就重跑整個 Event（3 頁）。

## C. 提示詞怎麼組
10. 正面：共用畫風詞（絕不加女僕 LoRA 觸發詞 mymaid25d） ＋ Event 的 `scene_prompt.common` ＋ 頁的 `scene.prompt`。
11. 負面：共用負面詞 ＋ Event 的 `scene_prompt.negative`。
12. 共用的文字（畫風詞、負面詞、清理指示）和數值（denoise、尺寸、壓暗）放在 scene workflow 的 `config`
    （`backend/data/workflows/scene_*.json`），管理站「系統設定」可以改；各時代自己的內容放在 era.json。
13. 提示詞只用英文；era.json 只放來源有寫的內容（場景卡原文或老闆給的文字），沒有來源就留空。

## D. 舊規則裡不再適用的
- 1290×2796、9:19.5 的裁切，以及「上下各 250 px 被蓋住」的算法。
- 每頁 3 種裁切位置、4 選 1、各 Event 自己的腳本和輸出檔名。
- 場景卡裡的 `same style as maid LoRA`：這是寫給人看的話，模型讀不懂，改由第 7 條的 mymaid25d 處理。
