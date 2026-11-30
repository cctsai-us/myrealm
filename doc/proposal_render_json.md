# 提案：每張產出的圖都附一個 JSON 檔（2026-11-26）

業主規定：每張產出的圖都要有一個 JSON 檔，記錄這張圖的所有屬性和 id。
同時處理 gpu_mgmt 的新結果格式：結果裡不再附 b64，改成用 url 下載。

## 檔案放哪裡
與 PNG 同一個資料夾、同一個檔名，只差副檔名：
```
ASSET_ROOT/maids/<maid_id>/outfit_<job_id>.png
ASSET_ROOT/maids/<maid_id>/outfit_<job_id>.json
```

## JSON 內容（範例）
```json
{
  "image": "outfit_0193....png",
  "asset_id": "0193...",
  "render_job_id": "0193...",
  "gpu_job_id": "0193...",
  "kind": "outfit",
  "maid_id": "0193...",
  "src": "/media/.../maids/<maid_id>/full.png",
  "ref": "/media/.../uploads/<sha>.png",
  "prompt": "...",
  "negative": null,
  "model": "qwen_image_edit_2511_lightning",
  "style": "outfit_edit",
  "seed": 123456789,
  "width": 832,
  "height": 1216,
  "template": "outfit_edit",
  "workflow": { "...": "送給 ComfyUI 的整張流程圖" },
  "gpu": { "filename": "...", "mime": "image/png", "bytes": 1834201, "machine": "ai-02", "exec_ms": 41234 },
  "created_at": 1764150000000
}
```

## 改哪些檔

### 1. backend/provider/gpu_mgmt.py
```python
def run(kind: str, payload: dict, wait_s: float) -> dict:
    ...
            if status == "done":
                return {**j["output"], "job_id": jid}                # the gpu_mgmt job id goes with the result
    ...
        while True:
            ...
            try:
                g = httpx.get(f"{base}/jobs/{jid}", params={"wait": min(left, 55)}, headers=h, timeout=70)
                g.raise_for_status()                                 # 5xx raises here
            except (httpx.TransportError, httpx.HTTPStatusError) as e:   # unreachable mid-job
                if isinstance(e, httpx.HTTPStatusError) and e.response.status_code < 500:
                    raise                                            # 4xx: a real refusal, handled below
                time.sleep(min(5, max(left, 0)))                     # short pause, still inside wait_s
                continue                                             # GET the same job again, never resend


def fetch(url: str) -> bytes:                                        # one output file: GET <GPU_MGMT_URL><url>
    try:
        base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")   # same settings as run()
    except RuntimeError as e:                                        # not set up here
        raise GpuUnavailable(str(e), "unreachable") from e
    try:
        r = httpx.get(f"{base}{url}", headers={"X-Api-Key": key}, timeout=120)   # same key as the job
        r.raise_for_status()                                         # 4xx/5xx -> error below
        return r.content                                             # the PNG
    except httpx.HTTPError as e:                                     # down or refused
        raise GpuUnavailable(f"gpu_mgmt: {type(e).__name__}", "unreachable") from e
```

### 2. backend/worker/render.py（run_one 的後半）
```python
        out = gpu_mgmt.run("comfyui_image", {"workflow": g}, WAIT_S)  # waits for a GPU and the picture
        f = (out.get("files") or [{}])[0]                            # the one saved image
        if not f.get("url"):                                         # nothing came back
            raise RuntimeError("no image in the result")
        d = asset.root() / "maids" / job["maid_id"]                  # her folder
        d.mkdir(parents=True, exist_ok=True)                         # first one: create it
        p = d / f"{kind}_{job['id']}.png"                            # one file per job
        p.write_bytes(gpu_mgmt.fetch(f["url"]))                      # downloaded from gpu_mgmt
        meta = {"image": p.name, "render_job_id": job["id"], "gpu_job_id": out.get("job_id"), "kind": kind,
                "maid_id": job["maid_id"], "src": job.get("src"), "ref": job.get("ref"), "prompt": job["prompt"],
                "negative": job.get("negative"), "model": MODEL[kind], "style": STYLE[kind], "seed": seed,
                "width": 832, "height": 1216, "template": TEMPLATE[kind], "workflow": g,
                "gpu": {k: f.get(k) for k in ("filename", "mime", "bytes", "machine")} | {"exec_ms": out.get("exec_ms")},
                "created_at": int(time.time() * 1000)}               # every attribute of this picture
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=30,
                       json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
                             "model": MODEL[kind], "seed": seed, "style": STYLE[kind], "width": 832, "height": 1216,
                             "gpu_job_id": out.get("job_id")})       # pending; gpu job id kept on the asset too
        r.raise_for_status()                                         # registered
        meta["asset_id"] = r.json().get("id")                        # our asset id
        p.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")   # next to the PNG
```
另外：刪掉 `import base64`；加上 `import time`；加上
`TEMPLATE = {"outfit": "outfit_edit", "new_maid": "new_maid"}`。
若 admin assets API 還不收 `gpu_job_id`，就在 router/controller 的登記欄位加上它（資料表已有這個欄位，0006）。

### 3. 其他會產圖的程式（同樣規則）
- script/personas/gen_personas.py、script/examples/maid_candidates.py：圖由 gpu_mgmt 直接傳到 Mac。
  每張圖旁邊也寫一個 JSON 檔（候選人屬性、提示詞、seed、模型、gpu_job_id），一起傳到 Mac。

## 驗證
1. 在拋棄式資料庫跑全部測試。新增測試，用假的 gpu_mgmt 回應驗證：
   - 圖和 JSON 都存下來，JSON 裡的每個欄位都對。
   - 中途 5xx 時只重新 GET，不重送工作。
2. 在 dev 後台真的排一張換裝圖，從資料庫回讀 asset，再打開 JSON 逐欄核對。
