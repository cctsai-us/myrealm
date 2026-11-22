# 透過 gpu_mgmt 呼叫 ComfyUI 產圖（並自動傳到 ms ~/Downloads）

2026-11-22，在 ai-02 上實測過：工作 `f62a7981…` 和 `9134a4a0…` 都成功，產出的圖出現在 ms 的 `~/Downloads/`。

## 1. 基本資訊

| 項目 | 值 |
|---|---|
| API | `http://127.0.0.1:8620`（只能在 ai-02 本機呼叫） |
| 金鑰 | `~/dev/gpu_mgmt/var/comfyui_client.key`（權限 600，用戶端名稱 `comfyui`） |
| Header | `X-Api-Key: <金鑰>` |
| 圖片工作類型 | `comfyui_image`（最長執行 900 秒） |
| 影片工作類型 | `comfyui_video`（最長執行 2400 秒） |
| 執行位置 | ai-02 的 GPU 0（ComfyUI :8100）和 GPU 3（:8101），由 gpu_mgmt 分派 |

不要直接呼叫 :8100 或 :8101。那樣會繞過 gpu_mgmt，和其他 GPU 工作搶記憶體。

## 2. 送出工作

```
POST /jobs?send_to=ms
Body: {"kind": "comfyui_image", "input": {"workflow": <ComfyUI API 格式的流程圖>}}
→ 201 {"id": "<工作 id>", "status": "queued"}
```

- `?send_to=ms`：產完後由 ai-02 用 scp 把檔案傳到 `ms:~/Downloads/`。不加這個參數就不傳。
- 能用的名稱存在 gpu_mgmt 資料庫的 `setting.send_targets`，目前只有 `{"ms": "ms:~/Downloads/"}`。不在清單上的名稱回 400 `job.send_to_unknown`。
- 只有 ComfyUI 類型的工作能用 `send_to`。其他類型回 400 `job.send_to_kind`。

## 3. 取得結果

```
GET /jobs/<工作 id>?wait=30      （同一把 X-Api-Key；最多等 30 秒才回應）
```

`status` 的值：`queued`、`assigned`、`running`、`done`、`failed`。完成後，`output` 長這樣：

```json
{
  "prompt_id": "...",
  "files": [{"filename": "maid_jp_120000_00001_.png", "mime": "image/png", "bytes": 1310506, "b64": "<base64>"}],
  "sent": {"to": "ms:~/Downloads/", "ok": true, "files": ["maid_jp_120000_00001_.png"], "error": null},
  "exec_ms": 9210
}
```

- `b64`：64 MB 以內的檔案，整個內容以 base64 放在這裡。超過 64 MB 時是 `null`，但 `send_to` 還是會傳整個檔案。
- `sent.ok = false` 時，`sent.error` 會寫原因（例如 ms 連不上）。這種情況工作仍是 `done`，圖還在 `files` 裡。

## 4. 檔案存在哪裡

- ai-02 本機：`~/dev/ComfyUI/output/gpu0/`（GPU 0 產的）或 `gpu3/`（GPU 3 產的）。檔名是 `<filename_prefix>_00001_.png`。
- gpu_mgmt 資料庫：`job.output` 欄位（含 base64）。
- 用了 `send_to=ms` 的話，ms 的 `~/Downloads/` 也有一份。
- 以上三處目前都不會自動刪除。

## 5. 提示詞要寫在流程圖裡

gpu_mgmt 沒有獨立的「prompt」欄位，提示詞要寫在流程圖的文字節點裡。

下面是 Z-Image-Turbo 的流程圖：8 步，960×1280，單張約 10 秒，可以商用。要改的地方：
- 節點 `"5"` 的 `text`：提示詞
- 節點 `"7"` 的 `width`、`height`：尺寸
- 節點 `"8"` 的 `seed`：種子，換數字就會出不同的圖
- 節點 `"10"` 的 `filename_prefix`：檔名開頭

```json
{
  "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
  "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
  "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
  "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
  "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": "日系 2D 動漫插畫，女僕咖啡廳的女僕，端著拿鐵和草莓蛋糕"}},
  "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
  "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 960, "height": 1280, "batch_size": 1}},
  "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
        "seed": 123456789, "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
  "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
  "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "maid_jp"}}
}
```

- 要品質更高、比較慢（50 步）的話，用 `~/dev/comfyui_tests/run_tests.py` 裡的 `qwen2512()`（Qwen-Image-2512，也可以商用）。
- 也可以在 ComfyUI 介面排好流程，用選單的「Export (API)」匯出，把 JSON 原樣放進 `workflow`。

## 6. 範例：curl

先把第 5 節的 JSON 存成 `wf.json`，然後：

```bash
KEY=$(cat ~/dev/gpu_mgmt/var/comfyui_client.key)
ID=$(jq -n --slurpfile wf wf.json '{kind:"comfyui_image", input:{workflow:$wf[0]}}' |
     curl -s -X POST 'http://127.0.0.1:8620/jobs?send_to=ms' -H "X-Api-Key: $KEY" \
          -H 'Content-Type: application/json' -d @- | jq -r .id)
# 每次最多等 30 秒，直到 done 或 failed
while :; do
  J=$(curl -s "http://127.0.0.1:8620/jobs/$ID?wait=30" -H "X-Api-Key: $KEY")
  S=$(echo "$J" | jq -r .status); echo "$S"
  [ "$S" = done ] || [ "$S" = failed ] && break
done
echo "$J" | jq '{error, sent: .output.sent, files: [.output.files[] | {filename, bytes}]}'
```

## 7. 範例：Python（ai-02 上用 conda env gpu_mgmt 執行）

```python
import random, time, httpx
from pathlib import Path

API = "http://127.0.0.1:8620"
H = {"X-Api-Key": Path("~/dev/gpu_mgmt/var/comfyui_client.key").expanduser().read_text().strip()}

def zturbo(prompt: str, prefix: str, w: int = 960, h: int = 1280) -> dict:
    """第 5 節的 Z-Image-Turbo 流程圖；每次隨機種子。"""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0],
              "latent_image": ["7", 0], "seed": random.randint(1, 2**48), "steps": 8, "cfg": 1.0,
              "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }

r = httpx.post(f"{API}/jobs", params={"send_to": "ms"}, headers=H, timeout=30,
               json={"kind": "comfyui_image", "input": {"workflow": zturbo("日系女僕，2D 動漫插畫", "maid")}})
jid = r.json()["id"]
while (j := httpx.get(f"{API}/jobs/{jid}", params={"wait": 30}, headers=H, timeout=60).json())["status"] not in ("done", "failed"):
    print(j["status"])
print(j["status"], j["error"], (j["output"] or {}).get("sent"))
```

## 7b. 從外部呼叫（例如 claude.ai 雲端 session）

外部不能連 `127.0.0.1:8620`，要改用 Cloudflare 網址 `https://gpu-dev1.0050.tech`。

這個網址前面有 Cloudflare Access 擋著，每個請求除了 `X-Api-Key`，還要帶服務權杖。沒帶權杖會被導去登入頁（302）。`/admin/*` 從外部一律回 404。

### 一次性設定（Cloudflare 選單是英文）

1. **建立服務權杖**
   - 開 https://one.dash.cloudflare.com/ → 左側 **Access** → **Service auth** → **Service Tokens** 分頁 → **Create Service Token**。
   - **Service token name**：`claude-cloud-gpu`。**Service Token Duration**：**Non-expiring**。
   - 按 **Generate token**，複製 **Client ID** 和 **Client Secret**。Secret 只會顯示這一次。
2. **讓這個權杖能通過**
   - **Access** → **Applications** → 找到 `gpu-dev1.0050.tech` → **Configure** → **Policies** 分頁。
   - 已經有 **Action = Service Auth** 的原則：在它的 **Include** → **Service Token** 加入 `claude-cloud-gpu`。
   - 沒有這種原則：按 **Add a policy**，**Action** 選 **Service Auth**，**Include** 選 **Service Token** = `claude-cloud-gpu`，然後 **Save**。
3. **在雲端 session 設定環境變數**
   - 位置：claude.ai/code → 該環境的設定 → 環境變數。不要把值貼在對話裡。
   - `GPU_API=https://gpu-dev1.0050.tech`
   - `GPU_KEY=`：ai-02 上 `cat ~/dev/gpu_mgmt/var/comfyui_client.key` 的內容
   - `CF_ACCESS_CLIENT_ID=`：第 1 步的 Client ID
   - `CF_ACCESS_CLIENT_SECRET=`：第 1 步的 Client Secret

### 程式要改的兩處（第 7 節的範例）

```python
import os
API = os.environ.get("GPU_API", "http://127.0.0.1:8620")          # 外部用 Cloudflare 網址，ai-02 本機用 localhost
H = {"X-Api-Key": os.environ["GPU_KEY"]}                            # gpu_mgmt 用戶端金鑰
if os.environ.get("CF_ACCESS_CLIENT_ID"):                           # 從外部呼叫時才需要
    H["CF-Access-Client-Id"] = os.environ["CF_ACCESS_CLIENT_ID"]
    H["CF-Access-Client-Secret"] = os.environ["CF_ACCESS_CLIENT_SECRET"]
```

- `?send_to=ms` 從外部一樣能用。傳檔是 ai-02 自己用 scp 傳到 ms，雲端那邊不需要能連到 ms。
- 長輪詢 `?wait=30` 經過 Cloudflare 也能用。Cloudflare 的單次請求上限約 100 秒，所以不要把 `wait` 設超過 90。

## 7c. 用參考圖產圖、圖轉影片

ComfyUI 的 `LoadImage` 只讀 ai-02 上的 `~/dev/ComfyUI/input/`，兩個 ComfyUI 共用這個資料夾。gpu_mgmt 目前不會幫你從網址下載圖片，所以要先把圖放進去。

- **以圖生圖**：`LoadImage` → `VAEEncode` → `KSampler`，`denoise` 設 0.5–0.8，越低越像原圖。
- **圖轉影片（5B）**：Wan 2.2 TI2V 5B，`Wan22ImageToVideoLatent` 接上 `start_image`。直式 704×1280、121 格（24 fps，5 秒），實測約 6.5 分鐘。
- **圖轉影片（14B）**：Wan 2.2 I2V 14B（fp8 加 4 步 lightx2v LoRA），用 `WanImageToVideo` 節點，480×832、81 格（16 fps，5 秒）。模型下載中（2026-11-22）。
- 範例腳本（ai-02 上的 `~/dev/comfyui_tests/examples/`）：
  - `send_to_live.py`：文字產圖，用法 `python send_to_live.py "<提示詞>" <檔名開頭>`
  - `maid_i2v.py`：圖轉影片，5B
  - `maid_i2v14b.py`：圖轉影片，14B

## 7d. 模型檔放在哪

所有模型檔都放在 19 TB 硬碟：`/media/cctsai/ai-data-02/cctsai/comfyui_models/_hf`。`~/dev/ComfyUI/models/_hf` 是指向那裡的連結（2026-11-22 搬移）。

新模型一律用 `~/dev/comfyui_download_models.sh` 下載，會自動存到大硬碟。不要把模型放在家目錄所在的小硬碟。

配音模型（BreezyVoice、Qwen3-TTS）放在 `/media/cctsai/ai-data-02/cctsai/tts_models/`。

## 8. 授權

- 可以商用：Qwen-Image-2512、Z-Image-Turbo。
- Qwen-Image-2.1：要不要用由你決定，目前沒有決定。
- See-through 外掛和它的模型：授權還沒查。

## 9. 錯誤碼

| HTTP | code | 意思 |
|---|---|---|
| 401 | `auth.bad_key` | 金鑰錯誤或已停用 |
| 400 | `job.unknown_kind` | 工作類型不存在 |
| 400 | `job.send_to_unknown` | `send_to` 名稱不在 `setting.send_targets` 裡 |
| 400 | `job.send_to_kind` | 不是 ComfyUI 類型的工作卻帶了 `send_to` |
| `status=failed` | — | 流程圖錯誤（例如節點名稱或模型檔名打錯），原因寫在 `error`，不會重試 |
| 回到 queued | — | GPU 記憶體不足之類的 GPU 問題，會自動換卡重試 |
