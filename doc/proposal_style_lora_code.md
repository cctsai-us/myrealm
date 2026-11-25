# 程式提案：gpu_mgmt 的 `train` 端點＋ai-02 第 1 張卡的訓練服務（2026-11-22，等老闆說「可以」才寫入）

老闆已同意：工具用 ai-toolkit（A）、可以改 gpu_mgmt。這份是實際程式碼，老闆說「可以」才寫進檔案。

## 檔案
| # | 檔案 | 動作 |
|---|---|---|
| 1 | `~/dev/lora_train/server.py` | 新增：第 1 張卡的訓練服務（只聽 127.0.0.1:8300），用 ai-toolkit 訓練 |
| 2 | `~/.config/systemd/user/lora_train@.service` | 新增；老闆執行 `systemctl --user enable --now lora_train@1` |
| 3 | `gpu_mgmt/backend/migrations/versions/0009_train.py` | 新增：`gpu.train_url`、端點加 `train`、kind `lora_train_zimage` |
| 4 | `gpu_mgmt/backend/provider/train.py` | 新增：送訓練工作、輪詢進度 |
| 5 | `gpu_mgmt/backend/model/tables.py` | `Gpu` 加 `train_url` 一行 |
| 6 | `gpu_mgmt/backend/controller/node.py` | `run()` 依端點選 provider（多 3 行） |
| 7 | `gpu_mgmt/backend/tests/test_train.py` | 新增：假的訓練服務，測派工、成功、失敗、逾時 |

## 1. `~/dev/lora_train/server.py`
```python
"""LoRA training for one card, called only by gpu_mgmt: CUDA_VISIBLE_DEVICES=<card> python -I server.py --port 8300."""
import argparse, base64, hashlib, json, os, subprocess, threading, uuid   # stdlib only
from pathlib import Path                                                   # paths
import uvicorn                                                             # HTTP server
from fastapi import FastAPI, HTTPException                                 # API + errors
from pydantic import BaseModel                                             # request schema

TOOLKIT = Path.home() / "dev/ai-toolkit"                                   # ostris ai-toolkit checkout
PY = Path.home() / "anaconda3/envs/ai_toolkit/bin/python"                  # its conda env
WORK = Path("/media/cctsai/ai-data-02/cctsai/lora_train")                  # datasets + outputs on the 19 TB disk
LORAS = Path.home() / "dev/ComfyUI/models/loras"                           # where ComfyUI finds LoRAs
app = FastAPI()                                                            # the one app
runs: dict[str, dict] = {}                                                 # run id -> {status, step, error, result}
busy = threading.Lock()                                                    # one training at a time on this card


class Img(BaseModel):                                                      # one training image
    b64: str                                                               # PNG/JPEG bytes, base64
    caption: str                                                           # its caption (trigger word included by caller)


class Train(BaseModel):                                                    # one training job (= gpu_mgmt job.input)
    name: str                                                              # output name, e.g. mymaid25d_v1
    trigger: str                                                           # trigger word, e.g. mymaid25d
    images: list[Img]                                                      # 10–60 images
    rank: int = 16                                                         # LoRA rank
    steps: int = 2000                                                      # training steps
    lr: float = 1e-4                                                       # learning rate


def config(run_dir: Path, t: Train) -> dict:
    """ai-toolkit job config: Z-Image-Turbo + its training adapter v2, LoRA only, float8 base to fit 20 GB."""
    return {"job": "extension", "config": {"name": t.name, "process": [{
        "type": "sd_trainer", "training_folder": str(run_dir / "out"), "device": "cuda:0",    # card from CUDA_VISIBLE_DEVICES
        "trigger_word": t.trigger,                                                              # prepended to captions
        "network": {"type": "lora", "linear": t.rank, "linear_alpha": t.rank},                  # LoRA size
        "save": {"dtype": "bf16", "save_every": t.steps, "max_step_saves_to_keep": 1},          # only the final file
        "datasets": [{"folder_path": str(run_dir / "data"), "caption_ext": "txt",               # image + .txt pairs
                      "resolution": [768, 1024], "cache_latents_to_disk": True}],               # full-body portraits
        "train": {"batch_size": 1, "steps": t.steps, "lr": t.lr, "optimizer": "adamw8bit",      # standard LoRA settings
                  "gradient_checkpointing": True, "noise_scheduler": "flowmatch", "dtype": "bf16"},
        "model": {"arch": "zimage", "name_or_path": "Tongyi-MAI/Z-Image-Turbo", "quantize": True,   # float8 base
                  "assistant_lora_path": "ostris/zimage_turbo_training_adapter/zimage_turbo_training_adapter_v2.safetensors"},
        "sample": {"sample_every": t.steps, "prompts": [f"{t.trigger}, an adult maid, whole body"],  # one check image
                   "width": 768, "height": 1536, "sample_steps": 8, "guidance_scale": 1.0}}]}}


def train(rid: str, t: Train) -> None:
    """Runs ai-toolkit in a child process; keeps step progress; links the LoRA into ComfyUI when done."""
    r, run_dir = runs[rid], WORK / rid                                     # state + folder of this run
    try:
        (run_dir / "data").mkdir(parents=True)                             # fresh dataset folder
        for i, im in enumerate(t.images):                                  # write image + caption pairs
            (run_dir / "data" / f"{i:03d}.png").write_bytes(base64.b64decode(im.b64))
            (run_dir / "data" / f"{i:03d}.txt").write_text(im.caption, encoding="utf-8")
        (run_dir / "job.json").write_text(json.dumps(config(run_dir, t)))  # the job config
        p = subprocess.Popen([str(PY), "-I", "run.py", str(run_dir / "job.json")], cwd=TOOLKIT,   # ai-toolkit
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=os.environ.copy())
        for line in p.stdout:                                              # progress lines like "  123/2000"
            (run_dir / "log.txt").open("a").write(line)                    # full log on disk
            if "/" + str(t.steps) in line:                                 # keep the latest step number
                r["step"] = line.split("/" + str(t.steps))[0].split()[-1]
        if p.wait() != 0:                                                  # training failed
            raise RuntimeError(f"ai-toolkit exit {p.returncode}")
        out = next((run_dir / "out").rglob(f"{t.name}.safetensors"))       # the final LoRA
        link = LORAS / f"{t.name}.safetensors"                             # ComfyUI name
        link.exists() or link.symlink_to(out)                              # never overwrite an existing LoRA
        r.update(status="done", result={"lora": link.name, "sha256": hashlib.sha256(out.read_bytes()).hexdigest()})
    except Exception as e:                                                 # report the type only (no secrets)
        r.update(status="failed", error=type(e).__name__ + ": " + str(e)[:300])
    finally:
        busy.release()                                                     # card free again


@app.post("/train")
def start(t: Train) -> dict:
    """Starts a run; 409 when this card is already training (gpu_mgmt treats it as a GPU error and retries later)."""
    if not t.name.replace("_", "").isalnum() or not 10 <= len(t.images) <= 60:   # safe file name, sane dataset size
        raise HTTPException(400, "bad name or image count")
    if (LORAS / f"{t.name}.safetensors").exists():                         # approved assets are never overwritten
        raise HTTPException(400, "lora name already exists")
    if not busy.acquire(blocking=False):                                   # one at a time
        raise HTTPException(409, "busy")
    rid = uuid.uuid4().hex                                                 # run id
    runs[rid] = {"status": "running", "step": "0", "error": None, "result": None}
    threading.Thread(target=train, args=(rid, t), daemon=True).start()     # train in the background
    return {"id": rid}


@app.get("/train/{rid}")
def status(rid: str) -> dict:
    """Progress of one run."""
    if rid not in runs:
        raise HTTPException(404, "unknown run")
    return runs[rid]


@app.get("/health")
def health() -> dict:
    return {"ok": True, "busy": busy.locked()}                             # gpu_mgmt report() uses this


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--port", type=int, default=8300)
    uvicorn.run(app, host="127.0.0.1", port=a.parse_args().port)          # local only, like ComfyUI
```

## 2. `~/.config/systemd/user/lora_train@.service`
```ini
[Unit]
Description=LoRA training on GPU %i (called only by gpu_mgmt)
[Service]
Environment=CUDA_VISIBLE_DEVICES=%i
Environment=HF_HOME=/media/cctsai/ai-data-02/cctsai/hf_cache
WorkingDirectory=%h/dev/lora_train
ExecStart=%h/anaconda3/envs/ai_toolkit/bin/python -I server.py --port 830%i
Restart=on-failure
[Install]
WantedBy=default.target
```

## 3. `0009_train.py`（照 0005 的寫法）
```python
"""LoRA training through gpu_mgmt (owner 2026-11-22). gpu.train_url = the training service of that card;
kind lora_train_zimage runs only on ai-02 card 1 (endpoints ["train"], so no chat or image job lands there while it trains)."""
from alembic import op
revision, down_revision, branch_labels, depends_on = "0009", "0008", None, None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE gpu ADD COLUMN train_url text;
    ALTER TABLE job_kind DROP CONSTRAINT job_kind_endpoint_check;
    ALTER TABLE job_kind ADD CONSTRAINT job_kind_endpoint_check
      CHECK (endpoint IN ('chat', 'generate', 'embed', 'comfyui', 'train'));
    UPDATE gpu SET train_url = 'http://127.0.0.1:8301', endpoints = '["train"]' WHERE machine = 'ai-02' AND idx = 1;
    INSERT INTO job_kind (code, model, endpoint, need_mb, priority, max_wait_s, max_run_s, max_tries, keep_alive,
                          options, machines, note) VALUES
      ('lora_train_zimage', 'ai-toolkit', 'train', 18000, 0, 86400, 14400, 1, '-', '{}', '["ai-02"]',
       'Z-Image-Turbo LoRA training (ai-toolkit); input {name, trigger, images[{b64, caption}], rank, steps, lr}')
    ON CONFLICT (code) DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("""
    DELETE FROM job WHERE kind = 'lora_train_zimage'; DELETE FROM job_kind WHERE code = 'lora_train_zimage';
    UPDATE gpu SET endpoints = NULL WHERE machine = 'ai-02' AND idx = 1;
    ALTER TABLE job_kind DROP CONSTRAINT job_kind_endpoint_check;
    ALTER TABLE job_kind ADD CONSTRAINT job_kind_endpoint_check CHECK (endpoint IN ('chat', 'generate', 'embed', 'comfyui'));
    ALTER TABLE gpu DROP COLUMN train_url;
    """)
```
- 注意：第 1 張卡目前在 gpu_mgmt 是「停用」狀態（今天為了訓練停掉 Gemma）。這個 migration 把它改成只收 `train`，由老闆決定何時重新啟用。

## 4. `provider/train.py`
```python
"""The training service of a card (one run at a time). Same errors as Ollama/ComfyUI: GpuError = retry on another card later,
JobError = the input is wrong (no retry)."""
import time                                                                # polling
import httpx                                                               # HTTP
from provider.ollama import GpuError, JobError                             # shared error types

POLL_S = 30                                                                # progress check every 30 s


def call(url: str, endpoint: str, model: str, body: dict, keep_alive, options: dict, max_run_s: int, beat=None) -> dict:
    """Starts the run and waits for it; returns {"lora", "sha256"}."""
    try:
        r = httpx.post(url.rstrip("/") + "/train", json=body, timeout=600)  # images are uploaded in this call
    except httpx.HTTPError as e:
        raise GpuError(f"train service unreachable: {type(e).__name__}") from e
    if r.status_code == 409:
        raise GpuError("card busy training")                               # try again later
    if r.status_code != 200:
        raise JobError(f"train rejected: {r.text[:200]}")                  # bad input, no retry
    rid, end = r.json()["id"], time.time() + max_run_s                     # run id + deadline
    while time.time() < end:
        time.sleep(POLL_S)
        try:
            s = httpx.get(f"{url.rstrip('/')}/train/{rid}", timeout=30).json()
        except httpx.HTTPError as e:
            raise GpuError(f"train service lost: {type(e).__name__}") from e
        if s["status"] == "done":
            return s["result"]
        if s["status"] == "failed":
            raise JobError(s["error"] or "training failed")
    raise JobError(f"training over {max_run_s} s")                          # too long
```

## 5–6. `tables.py`、`node.py` 的改動
```python
# model/tables.py, class Gpu: one new column
    train_url: Mapped[str | None] = mapped_column(Text)            # the training service of this card (None: none)

# controller/node.py, run(): pick the provider by endpoint
    url = {"comfyui": gpu.comfyui_url, "train": gpu.train_url}.get(kind.endpoint, gpu.ollama_url)   # where to send it
    call = call or {"comfyui": comfyui.call, "train": train.call}.get(kind.endpoint, ollama.call)   # which client
    if kind.endpoint in ("comfyui", "train") and not url:
        raise ollama.GpuError(f"no {kind.endpoint} service on {gpu.machine}/{gpu.idx}")
```

## 7. 測試（`tests/test_train.py`，用可丟棄的資料庫，不真的訓練）
1. 送 `lora_train_zimage` 工作，只會派給第 1 張卡。
2. 假服務回 done，工作結果有 `lora` 和 `sha256`。
3. 假服務回 failed，工作失敗、不重試。
4. 假服務回 409，工作退回排隊。
5. 超過 `max_run_s`，工作失敗。

## 老闆說「可以」之後的順序
1. 寫入 1–7，跑測試，貼結果。
2. 老闆執行 migration 與啟動服務（我給一行一行的指令）。
3. 等老闆核准 20–30 張訓練圖，送第一個訓練工作。
