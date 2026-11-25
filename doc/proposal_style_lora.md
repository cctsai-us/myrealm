# 提案：訓練我們自己的 2.5D 畫風 LoRA（2026-11-22，等老闆說「可以」才動手）

## 目的
把老闆選的 2.5D 畫風（`lock25d_anime_phone_bg_030828`）固定成一個 LoRA。之後每位新女僕套上它，畫風自動一致，不必挑圖、不必固定種子。

## 步驟
1. **訓練資料**：用做法 1（同種子）和做法 2（參考圖）產 40 張，老闆核准其中 20–30 張。
   - 每張附一句說明（髮色、眼睛、服裝），並寫上觸發詞 `mymaid25d`。
2. **訓練**：在 ai-02 第 1 張卡上，經 gpu_mgmt 的新端點 `train`。
   - Z-Image-Turbo LoRA，rank 16，約 2000 步。預估 1–2 小時，不花錢。
3. **驗證**：用 4 位新女僕各產 2 張，LoRA 強度分 0.6／0.8／1.0，結果放進 `~/Downloads/maid_style_3ways/3_style_lora/`。

## 訓練工具（老闆選一個，都免費、開源）
| # | 工具 | 說明 |
|---|---|---|
| A | ostris **ai-toolkit** | 社群最常用；支援 Z-Image-Turbo LoRA（附 turbo 訓練轉接器） |
| B | ModelScope **DiffSynth-Studio** | Z-Image 官方團隊的工具，支援 Z-Image LoRA 訓練 |

## 要改的檔案（照 proposal_tts.md 的做法：每張卡一個小服務，gpu_mgmt 派工作給它）
| 檔案 | 動作 |
|---|---|
| `~/dev/lora_train/server.py` | 新增：只聽 127.0.0.1；收到工作後用選定的工具訓練，完成後把 LoRA 放進 `ComfyUI/models/loras/` |
| `~/.config/systemd/user/lora_train@.service` | 新增：`lora_train@1`，要老闆同意才啟動 |
| `gpu_mgmt/backend/migrations/versions/0008_train.py` | 新增：`gpu.train_url`、端點加 `train`、kind `lora_train_zimage` |
| `gpu_mgmt/backend/provider/train.py` | 新增：呼叫訓練服務、查進度 |
| `gpu_mgmt/backend/controller/node.py`、`dispatch.py` | train 工作只派給有 `train_url` 的卡；工作逾時改為 4 小時 |
| `gpu_mgmt/backend/tests/test_train.py` | 新增測試（不真的訓練） |

## 工作的輸入／輸出
```
POST /jobs  kind=lora_train_zimage
input:  {"name": "mymaid25d_v1", "trigger": "mymaid25d", "images": [{"b64": ..., "caption": ...}], "rank": 16, "steps": 2000}
result: {"lora": "mymaid25d_v1.safetensors", "sha256": ..., "loss": [...]}
```

## 要老闆決定
1. 訓練工具：A 或 B。
2. 同意改 gpu_mgmt（上表），以及啟動 `lora_train@1` 服務（由老闆執行）。
