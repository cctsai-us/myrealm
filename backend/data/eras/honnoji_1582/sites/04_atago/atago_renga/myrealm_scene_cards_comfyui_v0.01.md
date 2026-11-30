# 給 ComfyUI 生圖 session：愛宕山連歌會的 3 張場景卡圖

v0.01 · 2026-11-26

標示「（提案）」的地方是規劃 session 的建議，老闆（CC）還沒決定；其餘是企劃書已決定的規則。

## 1. 要做什麼

把 3 張實景照片轉成和女僕立繪同一畫風的場景插圖，做為「我的戰場」裡「愛宕山連歌會」這個史實的 3 頁背景。

| 頁 | 來源照片 | 內容 | 頁面上會疊的東西 |
|---|---|---|---|
| 第 1 頁 | 01a.jpg（霧中山路） | 時間、地點 | 時間與地點文字 |
| 第 2 頁 | 02a.jpg（石階） | 主要人物、真實歷史 | 主要人物胸部以上半身像、歷史文字 |
| 第 3 頁 | 03.jpg（往山頂神社的石階） | 斷紋登場、被竄改的內容 | 斷紋成員、被竄改的文字、女僕空位、「派女僕・任務經費」按鈕 |

順序固定：01a → 02a → 03。

## 2. 來源檔

- 位置：老闆 Mac 的 `~/Downloads/bandits/`（ai-02 可用 `scp ms:~/Downloads/bandits/01a.jpg .` 取得，其他兩張同理）。
- 尺寸：
  - 01a.jpg 3648 × 5472（2:3）
  - 02a.jpg 5504 × 8256（2:3）
  - 03.jpg 3368 × 6000（約 9:16）

## 3. 輸出規格

- 畫風：用和女僕立繪相同的已訓練 LoRA 與 ComfyUI 工作流程。
- 場景圖裡不要畫人物；人物（主要人物、斷紋、女僕）之後另外疊上去。
- 不要放任何文字、標誌、浮水印。
- 尺寸（提案）：1290 × 2796（9:19.5）。
  - 先把原圖裁成 9:19.5，再縮到 1290 × 2796。
  - 以高度為準、左右裁掉：01a 保留寬 2526、02a 保留寬 3810、03 保留寬 2769。
  - 裁切位置（置中或偏左偏右）老闆還沒決定，先置中，另外各出一張偏左、偏右的版本給老闆挑。
- 重要內容放在中間 1290 × 2294（提案）；上下各約 250 px 可能被 LINE 標題列和底部分頁列蓋住。
- 疊字區（提案）：畫面下方約 1/3 保持構圖簡單、亮度較低，方便放文字；第 2、3 頁中間留空間給人物半身像。

## 4. 生圖做法（提案）

1. 用 img2img（或 ControlNet 的 depth / lineart）保留原照片的構圖，把寫實照片轉成插畫風。
2. denoise 從 0.45 開始試，構圖跑掉就往下調，太像照片就往上調。
3. 提示詞方向：
   - 共通：anime background art, same style as maid LoRA, Japan 1582, Mount Atago, no people, no text
   - 01a：misty mountain path through tall cedar and pine trees, early morning fog, soft light
   - 02a：old stone stairs on a mountain slope, autumn leaves, moss, quiet atmosphere
   - 03：long stone stairs leading up to a mountain shrine gate, dusk, slightly ominous mood（第 3 頁是斷紋登場）
4. 每頁 4 選 1，挑構圖最接近原照、沒有出現人物和文字的那張。

## 5. 交付

- 存回老闆 Mac 的 `~/Downloads/bandits/`，檔名：
  - `atago_scene_01_center.png`、`atago_scene_01_left.png`、`atago_scene_01_right.png`
  - `atago_scene_02_center.png`、`atago_scene_02_left.png`、`atago_scene_02_right.png`
  - `atago_scene_03_center.png`、`atago_scene_03_left.png`、`atago_scene_03_right.png`
- 完成後把 9 張圖給老闆看，由老闆挑選；不要自行決定採用哪一張。
