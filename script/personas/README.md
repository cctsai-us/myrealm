# 《我的女僕》候選女僕產生器

給 ai-02 上負責產圖的工作階段使用。定義檔與腳本由企劃端維護；產圖端只執行，不改定義檔內容。

## 檔案

| 檔案 | 用途 |
|---|---|
| `traits.json` | 外觀屬性池：每個屬性一組選項，各有權重（越小越稀有） |
| `personas.json` | 四種原型（cand1 至 cand4）：個性、過去、面試台詞、年齡、預設表情；以及共用的制服、姿勢、畫風 |
| `gen_personas.py` | 抽外觀、組提示詞、透過 gpu_mgmt 呼叫 ComfyUI（Z-Image-Turbo）產圖 |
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

## 規則

1. 所有女僕都是成年女性，提示詞一律含 `adult woman`。
2. 四人穿同一套制服（`personas.json` 的 `shared.uniform`），不要改成其他服裝。
3. 立繪一律全身、正面、純淺灰背景、雙手不擋身體、瀏海不遮眼，方便之後拆部件。
4. 只呼叫 gpu_mgmt（`127.0.0.1:8620`），不要直接呼叫 ComfyUI 的 :8100 或 :8101。
5. 要新增或修改外觀選項，請改 `traits.json`；要改個性或台詞，請改 `personas.json`。不要在腳本裡寫死。
