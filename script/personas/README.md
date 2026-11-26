# 《我的女僕》候選女僕產生器

給 ai-02 上負責產圖的工作階段使用。定義檔與腳本由企劃端維護；產圖端只執行，不改定義檔內容。

## 檔案

| 檔案 | 用途 |
|---|---|
| `backend/data/templates/maid/traits.json` | 外觀屬性池：每個屬性一組選項，各有權重（越小越稀有） |
| `backend/data/templates/maid/personas.json` | 四種原型（cand1 至 cand4）：個性、過去、面試台詞、年齡、預設表情；以及共用的制服、姿勢、畫風 |
| `backend/data/templates/mansion/mansion_names.json` | 館名字庫：10 個字組；先選兩組、各抽一字，再加 000–999 編號 |
| `backend/data/templates/mansion/mansion_traits.json` | 館的特徵：通往的地方與時代、建築樣式、規模、色調、特徵建築、庭園、燈色、氣息、房間 |
| `backend/data/templates/mansion/style_prompts.json` | 21 種館樣式的試產提示詞（寫實建築照片＋一點動畫背景色調） |
| `gen_personas.py` | 抽女僕外觀與館、組提示詞、透過 gpu_mgmt 呼叫 ComfyUI（Z-Image-Turbo）產圖 |
| `mansions/` | 每抽一座館存一個檔（`mansion_<種子>.json`） |
| `sets/` | 每抽一組候選人存一個檔（`set_<種子>.json`） |
| `manifests/` | 每次產圖的紀錄：檔名、種子、提示詞、工作 id、狀態 |

## 流程

1. **抽一組候選人（roll）**：四種原型各配一組隨機外觀。`traits.json` 的 `unique_in_set` 列出的屬性，四人一定不重複（身高、體型、臉型、眼型、瞳色、膚色、髮色、造型、代表色）。每位女僕有一個協會登錄編號（No.xxxxxx）。
2. **產立繪（render）**：讀這組候選人，組成提示詞送給 gpu_mgmt。

## 執行（ai-02，conda env `gpu_mgmt`）

```bash
conda activate gpu_mgmt
python gen_personas.py roll                                   # 抽一組，印出四人外觀並存到 sets/
python gen_personas.py roll --count 5 --seed 42               # 用固定種子抽 5 組（相同種子結果相同）
python gen_personas.py render sets/set_42.json --dry-run      # 只印提示詞，不送工作
python gen_personas.py render sets/set_42.json                # 4 位 × 4 畫風 × 2 張 + 合照，共 40 張
python gen_personas.py render sets/set_42.json --style novel --variations 4
python gen_personas.py render sets/set_42.json --archetype cand2
python gen_personas.py roll-render --style game               # 抽一組並直接產圖
python gen_personas.py names --count 10                       # 只抽館名
python gen_personas.py mansion --count 3 --seed 1             # 抽館：館名＋特徵＋房間
python gen_personas.py mansion --render --style novel         # 抽館並產外觀插圖（1536x1024）
```

- 產完預設傳到 `ms:~/Downloads/`；加 `--send-to ""` 則不傳。
- 檔名：`<set_id>_<原型>_<登錄編號>_<畫風>_v<序號>_00001_.png`，例如 `set_42_cand2_043597_novel_v0_00001_.png`。

## 外觀屬性（`traits.json`）

每個屬性只抽一個值。

| 屬性 | 說明 | 選項數 |
|---|---|---|
| `height` | 身高區間，抽到後在區間內再抽公分數 | 5 |
| `body_type` | 體型 | 5 |
| `face` | 臉型 | 6 |
| `eye_shape` | 眼型 | 6 |
| `eye_color` | 瞳色（紫羅蘭、紅寶石、異色瞳為稀有） | 9 |
| `brows` | 眉型 | 5 |
| `skin` | 膚色 | 6 |
| `hair_length` | 頭髮長度 | 5 |
| `hair_texture` | 直髮或捲髮 | 4 |
| `hair_color` | 髮色（櫻花粉、薰衣草紫為稀有） | 10 |
| `hair_style` | 造型；`min_rank`、`max_rank` 限制可搭配的長度，例如盤髮需要及肩以上 | 10 |
| `mole` | 痣的位置，多數女僕沒有 | 7 |
| `features` | 其他臉部特徵：酒窩、雀斑、虎牙、豐唇 | 5 |
| `accessories` | 配件：眼鏡、耳骨夾、髮夾、單片眼鏡（稀有） | 6 |
| `signature_color` | 代表色，畫成髮帶，另有 `hex` | 8 |

- 權重小於等於 `rare_weight_max`（3）的選項算稀有，會記錄在每位女僕的 `rare` 欄位。
- 頭髮四項由程式組成一句：`<長度> <直捲> <髮色> hair <造型>`，所以頭髮的 `en` 只寫形容詞或造型片語。
- 年齡與預設表情來自原型（`personas.json`），不隨機。

## 館的特徵（`mansion_traits.json`）

1. 先抽「通往的地方與時代」（12 個地方，另有稀有的「無法辨認的時代」），再從該地允許的建築樣式中抽一個（共 16 種樣式）。
2. 其餘屬性各抽一個：規模、色調、特徵建築（附遊戲效果）、庭園、燈色（小鎮地圖上的燈）、氣息（給女僕台詞用）。
3. 標 `requires_coastal` 的選項（小燈塔、海風）只出現在靠海的地方。
4. 房間共 12 間：大廳與東廂固定，其餘從 16 種房間抽 10 間，每間附解鎖效果。

## 規則

1. 所有女僕都是成年女性，提示詞一律含 `adult woman`。
2. 四人穿同一套制服（`personas.json` 的 `shared.uniform`），不要改成其他服裝。
3. 立繪一律全身、正面、純淺灰背景、雙手不擋身體、瀏海不遮眼，方便之後拆部件。
4. 只呼叫 gpu_mgmt（`127.0.0.1:8620`），不要直接呼叫 ComfyUI 的 :8100 或 :8101。
5. 要新增或修改外觀選項，請改 `traits.json`；要改個性或台詞，請改 `personas.json`。不要在腳本裡寫死。

## 館的平面圖

- `mansion_traits.json` 的 `layout` 是平面圖範本：一樓 7 格、二樓 6 格，每格有 `rect`（0–1 比例）。
  - 一樓中間固定是大廳（上方是館的門，下方是正門），右上固定是東廂。
  - 二樓中上固定是走廊・樓梯。
  - 其餘 10 間由抽到的房間填入；房間的 `floor` 欄位限定樓層（1＝一樓、2＝二樓、0＝都可以）。
- 抽館時結果寫在 `floor_plan`：每層的每一格是哪個房間、`rect` 在哪。
- 產平面圖插圖：`python gen_personas.py mansion --seed 42 --plans`（每層一張 1024x1024，俯視、無文字）。
- 插圖一律畫成所有房間清楚可見。房名、霧、館的門與正門的標記，都由 App 依 `rect` 疊在圖上，不畫進圖裡。

## 女僕的「關於她」（personas.json 的 about）

每個原型的 `about` 是選項池，每個選項有 `v`（值）和 `say`（主人點這一項時，她說的話）。抽女僕時由程式挑選，寫進 sets/*.json 的 `maids[].about`：

| 欄位 | 每位抽幾個（shared.about_pick） |
|---|---|
| birthday | 隨機月日，同一組四位不重複 |
| likes 喜歡 | 3 |
| dislikes 不喜歡 | 2 |
| hobby 興趣 | 2 |
| favorite_food 愛吃 | 1 |
| weak_point 不擅長 | 1 |
| line 自我介紹第一句 | 固定 |

每個原型：喜歡 8 選 3、不喜歡 5 選 2、興趣 5 選 2、愛吃 5 選 1、不擅長 4 選 1。要增減選項，直接改 personas.json。

## 用 Blender 組館白模（build_mansion.py）

在 Mac 上跑（Blender 不需要開視窗）：

    cd <解壓後的 mansion_blender 資料夾>
    /Applications/Blender.app/Contents/MacOS/Blender -b -P build_mansion.py -- samples/mansion_25.json out/

每座館輸出到 out/mansion_<seed>/：exterior.png（外觀）、plan_1F.png、plan_2F.png（1024x1024，與 layout 的 rect 對齊）、layout.json、mansion.blend。

- 外觀規則（每種樣式的牆色、屋頂型式、拱窗、塔樓、迴廊、女兒牆）都在 blender_kit.json。
- 這些是白模參考圖：ai-02 用它們做 ControlNet 的 depth / canny，再上色成最終畫風。
- samples/ 內有四座範例館：5 閩南紅磚大厝、19 娘惹宅邸、25 大正洋館、31 維多利亞哥德式洋館。

## 館樣式試產（styles）

21 種館樣式（已移除台灣巴洛克洋樓、閩南紅磚大厝）的提示詞在 style_prompts.json：寫實建築照片為主，疊一點動畫背景色調。

    python gen_personas.py styles                    # 21 種 × 3 張，1536x1024
    python gen_personas.py styles --only tudor,riad  # 只跑指定樣式
    python gen_personas.py styles --dry-run          # 只印提示詞

看結果決定哪些樣式只靠提示詞就夠，哪些需要 LoRA。
