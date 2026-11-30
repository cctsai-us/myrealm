# 給 ComfyUI 生圖 session：愛宕神社抽籤的 3 張場景卡圖

v0.02 · 2026-11-26（老闆已選定 3 張底圖；圖已下載到本資料夾；規格與做法沿用「愛宕山連歌會」v0.02）

用詞：時代（Era）→ 地點（Site）→ 史實（Event）。地點：愛宕山；史實：愛宕神社抽籤（愛宕山的第二個史實）。

## 1. 要做什麼

把 3 張實景照片轉成和女僕立繪同一畫風的場景插圖，做為這個史實的 3 頁背景。

| 頁 | 內容 | 頁面上會疊的東西 |
|---|---|---|
| 第 1 頁 | 天正 10 年 5 月 27 日，愛宕山山頂的愛宕權現 | 時間與地點文字 |
| 第 2 頁 | 明智光秀在神前抽籤（真實歷史） | 主要人物胸部以上半身像、歷史文字 |
| 第 3 頁 | 斷紋夜裡在山上的堂舍放火 | 斷紋成員、被竄改的文字、女僕空位、「派女僕・任務經費」按鈕 |

## 2. 來源檔

圖已經下載好，放在老闆 Mac 的 `~/Downloads/atago_omikuji/`（ai-02 用 `scp ms:~/Downloads/atago_omikuji/*.jpg .` 取得）：

| 頁 | 本機檔名 | 尺寸 |
|---|---|---|
| 第 1 頁 | p1_torii.jpg | 4211 × 2800 |
| 第 2 頁 | p2_entrance.jpg | 4211 × 2800 |
| 第 3 頁（底圖） | p3_shaden.jpg | 4211 × 2800 |
| 第 3 頁（火焰參考） | p3_fire_reference_kinkaku.jpg | 2699 × 1600 |

原圖出處（Wikimedia Commons）：

| 頁 | 檔案 | 原始尺寸 | 授權 | 原圖網址 |
|---|---|---|---|---|
| 第 1 頁 | 山頂神社前的鳥居、石燈籠、杉林 | 6016 × 4000 | CC0 | https://upload.wikimedia.org/wikipedia/commons/4/48/Atago-jinja_%28Kyoto%29_torii.JPG |
| 第 2 頁 | 石階往上通到社殿 | 6016 × 4000 | CC0 | https://upload.wikimedia.org/wikipedia/commons/3/3c/Atago-jinja_%28Kyoto%29_entrance.JPG |
| 第 3 頁（底圖） | 社殿外觀 | 6016 × 4000 | CC0 | https://upload.wikimedia.org/wikipedia/commons/7/70/Atago-jinja_%28Kyoto_city%29_shaden.JPG |
| 第 3 頁（火焰參考） | 川端龍子《金閣炎上》 | 4130 × 2448 | 公有領域 | https://upload.wikimedia.org/wikipedia/commons/3/3f/Kawabata_Ry%C5%ABshi_-_Kinkakuji-Temple_on_Fire.jpg |


## 3. 輸出規格（同連歌會 v0.02）

- 畫風：用和女僕立繪相同的已訓練 LoRA 與 ComfyUI 工作流程。
- 場景圖裡不要畫人物；不要放任何文字、標誌、浮水印。
- 去掉照片裡的現代物品（電線、告示牌、塑膠布、現代參拜者等）。
- 尺寸 1290 × 2796（9:19.5）：以高度 2800 為準裁成 1292 × 2800，再縮到 1290 × 2796。
- 重要內容放在中間 1290 × 2294；上下各約 250 px 可能被 LINE 標題列和底部分頁列蓋住。
- 疊字區：畫面下方約 1/3 構圖簡單、亮度較低；第 2、3 頁中間留空間給人物半身像。
- 裁切位置：每頁出置中、偏左、偏右三個版本，由老闆挑。

## 4. 生圖做法

1. img2img（或 ControlNet depth / lineart）保留原照片構圖，轉成插畫風；denoise 從 0.45 開始試。
2. 提示詞方向：
   - 共通：anime background art, same style as maid LoRA, Japan 1582, Mount Atago summit shrine, no people, no text
   - 第 1 頁：stone torii and stone lanterns among tall cedar trees at the mountain top shrine, late May, soft morning light
   - 第 2 頁：stone stairs leading up to wooden shrine halls, sacred quiet atmosphere, daytime
   - 第 3 頁：wooden shrine halls and corridors on fire at night, flames spreading along the roof, embers and smoke, ominous mood
3. 第 3 頁：
   - 底圖用社殿外觀照片，改成夜晚，再加上火焰。
   - 火焰的顏色、形狀、煙的樣子參考《金閣炎上》（可用 IP-Adapter 或當作風格參考圖），但建築一律用愛宕神社社殿，不要畫成金閣寺。
   - 第 3 頁的 denoise 可能要比第 1、2 頁高，才加得出火焰；構圖跑掉就往下調。
4. 每頁 4 選 1，挑構圖最接近原照、沒有人物和文字的那張。

## 5. 交付

- 存回老闆 Mac 的 `~/Downloads/atago_omikuji/`（用 scp 傳到 ms），檔名：
  - `atago_omikuji_01_center.png`、`atago_omikuji_01_left.png`、`atago_omikuji_01_right.png`
  - `atago_omikuji_02_center.png`、`atago_omikuji_02_left.png`、`atago_omikuji_02_right.png`
  - `atago_omikuji_03_center.png`、`atago_omikuji_03_left.png`、`atago_omikuji_03_right.png`
- 完成後把 9 張圖給老闆看，由老闆挑選；不要自行決定採用哪一張。
