# 給 ComfyUI 生圖 session：百韻奉納的 3 張場景卡圖

v0.02 · 2026-11-26（第 1、3 頁改用高解析度原圖，不需放大；老闆已選定 3 張底圖；圖已下載到本資料夾；規格與做法沿用「愛宕神社抽籤」v0.02）

用詞：時代（Era）→ 地點（Site）→ Event。地點：愛宕山；Event：百韻奉納（愛宕山的第三個 Event）。

## 1. 要做什麼

把 3 張實景照片轉成和女僕立繪同一畫風的場景插圖，做為這個 Event 的 3 頁背景。

| 頁 | 內容 | 頁面上會疊的東西 |
|---|---|---|
| 第 1 頁 | 天正 10 年 5 月 28 日，愛宕山（登山口清滝的神社） | 時間與地點文字 |
| 第 2 頁 | 連歌會的百韻懷紙奉納到神前，交給威德院保管（真實歷史） | 主要人物胸部以上半身像、歷史文字 |
| 第 3 頁 | 斷紋半夜潛進威德院，要把懷紙正本換成假懷紙 | 斷紋成員、被竄改的文字、女僕空位、「派女僕・任務經費」按鈕 |

## 2. 來源檔

圖已經下載好，放在老闆 Mac 的 `~/Downloads/atago_hyakuin/`（ai-02 用 `scp ms:~/Downloads/atago_hyakuin/*.jpg .` 取得）：

| 頁 | 本機檔名 | 尺寸 |
|---|---|---|
| 第 1 頁 | p1_kiyotaki_shrine.jpg | 3733 × 2800 |
| 第 2 頁 | p2_tsukinowadera.jpg | 4200 × 2800 |
| 第 3 頁 | p3_obaiin.jpg | 3730 × 2800 |

原圖出處（Wikimedia Commons）：

| 頁 | 內容 | 原始尺寸 | 原圖網址 |
|---|---|---|---|
| 第 1 頁 | 清滝的神社，兩座鳥居和參道 | 4608 × 3456 | https://upload.wikimedia.org/wikipedia/commons/f/f6/Kiyotaki_Shrine_20210308_04.jpg |
| 第 2 頁 | 愛宕山月輪寺本堂（代表威德院） | 5134 × 3423 | https://upload.wikimedia.org/wikipedia/commons/5/5c/Tsukinowadera.jpg |
| 第 3 頁 | 大德寺黃梅院室內，相連的和室（代表威德院的僧坊） | 5236 × 3931 | https://upload.wikimedia.org/wikipedia/commons/3/3e/Obaiin_Daitokuji_%28Kita-Ku_Kyoto%29_Indoor_hdsr_S5_07.jpg |

## 3. 輸出規格（同愛宕神社抽籤 v0.02）

- 畫風：用和女僕立繪相同的已訓練 LoRA 與 ComfyUI 工作流程。
- 場景圖裡不要畫人物；不要放任何文字、標誌、浮水印。
- 去掉照片裡的現代物品（電線、告示牌、說明牌、塑膠布、現代參拜者、電燈等）。
- 尺寸 1290 × 2796（9:19.5）：以高度 2800 為準裁成 1292 × 2800，再縮到 1290 × 2796。三張都不需要放大。
- 重要內容放在中間 1290 × 2294；上下各約 250 px 可能被 LINE 標題列和底部分頁列蓋住。
- 疊字區：畫面下方約 1/3 構圖簡單、亮度較低；第 2、3 頁中間留空間給人物半身像。
- 裁切位置：每頁出置中、偏左、偏右三個版本，由老闆挑。

## 4. 生圖做法

1. img2img（或 ControlNet depth / lineart）保留原照片構圖，轉成插畫風；denoise 從 0.45 開始試。
2. 提示詞方向：
   - 共通：anime background art, same style as maid LoRA, Japan 1582, Mount Atago, no people, no text
   - 第 1 頁：two stone torii and an approach path to a small village shrine at the foot of Mount Atago, cedar trees, late May fresh green leaves, early morning mist
   - 第 2 頁：old wooden Buddhist temple hall with cypress-bark roof in a mountain forest, quiet monastery atmosphere, daytime
   - 第 3 頁：connected tatami rooms of a mountain temple at night, shoji screens dark blue with moonlight, a single candle or oil lamp, deep shadows, tense mood
3. 第 1 頁：照片裡的紅葉、枯枝改成初夏的綠葉；注連繩可以保留。
4. 第 2 頁：照片前方若有現代的石砌、圍欄、雜物，改成土地或草叢。
5. 第 3 頁：
   - 把照片的白天改成深夜，天花板的電燈、地上的陽光都拿掉，障子透進一點月光，室內只有一盞燭台或燈台的光。
   - 夜景要 denoise 比第 1、2 頁高；構圖跑掉就往下調。
6. 每頁 4 選 1，挑構圖最接近原照、沒有人物和文字的那張。

## 5. 交付

- 存回老闆 Mac 的 `~/Downloads/atago_hyakuin/`（用 scp 傳到 ms），檔名：
  - `atago_hyakuin_01_center.png`、`atago_hyakuin_01_left.png`、`atago_hyakuin_01_right.png`
  - `atago_hyakuin_02_center.png`、`atago_hyakuin_02_left.png`、`atago_hyakuin_02_right.png`
  - `atago_hyakuin_03_center.png`、`atago_hyakuin_03_left.png`、`atago_hyakuin_03_right.png`
- 完成後把 9 張圖給老闆看，由老闆挑選；不要自行決定採用哪一張。
