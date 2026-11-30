# 提案：換服裝的改圖工作改送 comfyui_edit（2026-11-26）

## 問題（0050tech 16:39 回報，我已在 worker 紀錄核對過）
- `worker/render.py` 第 83 行，換服裝的 Qwen-Image-Edit 圖一律用 `comfyui_image` 送出。
- `comfyui_image` 跑在 ai-02/3，那張卡沒有常駐 20 GB 的改圖模型，每次從慢速硬碟載入。
- 16:33 那張（gpu 工作 c8540211）跑了 179 秒，後面排隊的別的專案工作多等了 100–135 秒。
- ai-02/0 只收 `comfyui_edit`，模型常駐，今天每張 10–20 秒。

## 改法：送哪種工作、哪張卡，寫在範本檔裡（和 style_25d.json 一樣），不寫死在程式

### 1. `backend/data/templates/render/outfit_edit.json`（加兩個鍵，graph 不動）
```json
  "kind": "comfyui_edit",
  "gpu_id": "ai-02/0",
```
- `kind`：gpu_mgmt 的工作種類；ai-02/0 只收這種。
- `gpu_id`：常駐 Qwen-Image-Edit 的卡。

### 2. `backend/worker/render.py` 第 83 行
```python
    tf = json.loads((TEMPLATES / f"{TEMPLATE[kind]}.json").read_text(encoding="utf-8"))   # this kind's template file
    out = gpu_mgmt.run(tf.get("kind", "comfyui_image"), {"workflow": g, "images": images}, WAIT_S,   # its job kind; old files: comfyui_image
                       gpu_id=tf.get("gpu_id"))                  # its card, or any card when the file names none
```

### 3. `backend/tests/test_gpu_mgmt.py`（加 1 個測試）
```python
def test_outfit_goes_as_edit(monkeypatch, tmp_path):                 # the outfit edit is routed to the edit card
    sent = []                                                        # (kind, gpu_id) of each run() call
    monkeypatch.setattr(render.gpu_mgmt, "run",                      # fake gpu_mgmt: records the call, returns a file
                        lambda k, p, w, gpu_id=None: sent.append((k, gpu_id)) or {"files": [{"url": "/f"}], "job_id": "j"})
    ...                                                              # same fake fetch/API as the existing outfit test
    assert sent[0] == ("comfyui_edit", "ai-02/0")                    # step 1: edit card
    assert sent[1] == ("comfyui_anima", "ai-02/2")                   # step 2: the 2.5D pass, unchanged
```

## 驗證
1. 拋棄式 DB 跑全部測試。
2. 您重啟 worker 後，在 dev 再跑一張換服裝，從 worker 紀錄和 gpu_mgmt 讀回：第 1 步的種類是 comfyui_edit、卡是 ai-02/0、時間在 20 秒左右。

## 另一個事實（這次不改）
新女僕（`new_maid.json`，Anima）也是用 `comfyui_image` 送出；2.5D 那步送 `comfyui_anima` 到 ai-02/2，16:37 那張 24 秒。
