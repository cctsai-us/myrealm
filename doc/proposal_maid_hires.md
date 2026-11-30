# 提案：女僕高解析度（hi-res 重畫，可在設定頁調整）

2026-11-29 myrealm_07。老闆核准：(1) 新女僕第一張改高解析度；(2) 已核准的 5 位重做；強度 0.45；要可以設定。
已和 05 分好工：這幾支 05 都沒在改，由我加；改完列給 05。

## 測試結果（/media/cctsai/ai-data-02/cctsai/myrealm_probes/maid_hires/）
粉髮 foJIbOnIQrRL，用她原本的生成文字和 seed 791654481：
- 直接生成 1664×2432：變成另一個人。
- 先生成 832×1216 → 潛空間放大 2 倍（bislerp）→ 同設定再跑一次，強度 0.45 → 1664×2432：同一個人，細節清楚很多。

## 發現的連帶問題
- 換服裝（`templates/render/outfit_edit.json`，Qwen）固定輸出 832×1216。只把第一張做大的話，換完服裝又會縮回去。
- 2.5D（`style_graph`）是在原圖上重畫，尺寸跟著輸入走。
- 所以 **2.5D 也加同樣的 hi-res**：換服裝之後的 2.5D 會把圖放大回高解析度。這樣不必改 Qwen 範本（依規定，範本不動）。

## 檔案
```
backend/data/workflows/maid_base_anima.json   改  + "config": {"hires_scale": 2.0, "hires_denoise": 0.45, "hires_upscale_method": "bislerp"}
backend/data/workflows/style_25d_anima.json   改  + 同上（換服裝之後的 2.5D 也放大）
backend/controller/workflow.py                改  + active(db, step)、save_config(db, code, config)
backend/router/admin.py                       改  + PUT /workflows/{code}/config
backend/controller/outfit_render.py           改  排 new_maid / outfit 時，把 config 放進 job（4 個地方，只加一個欄位）
backend/worker/render.py                      改  + _hires(g, cfg)；new_maid_graph、style_graph 套用；紀錄寫實際尺寸
web/apps/admin/src/app/[locale]/settings/page.tsx  改  workflow 卡片加 config 的 JSON 編輯框 + 儲存
web/apps/admin/src/i18n/locales/*.json        改  新增 wfConfig、wfSave 兩個詞（4 種語言）
script/maid_hires_redo.py                     新  已核准的 5 位重做（見最後一節）
```
注意：05 說要在 `backend/data/templates/workflow.json` 加一行 config 說明。但規定是「不改 templates」，所以我**不改**。要不要加，請老闆決定。

## 程式（重點）
```python
# backend/controller/workflow.py
def active(db, step: str) -> dict:                                   # the workflow in use for one step
    code = setting.get(db, ACTIVE)[step]                             # step -> code
    return setting.get(db, f"wf.{code}")                             # the whole workflow (config inside)


def save_config(db, code: str, config: dict) -> dict:                # settings page: edit a workflow's config
    f = WF_DIR / f"{code}.json"                                      # the repo file is the source
    if not f.is_file():
        raise AppError(404, "wf.not_found", "沒有這個 workflow")
    v = json.loads(f.read_text(encoding="utf-8"))
    v["config"] = config                                             # replaced as sent
    f.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # file first
    setting.put(db, f"wf.{code}", v, f"出圖 workflow：{v['name']['zh_tw']}（{v['status']}）")   # then the DB copy
    return v

# backend/router/admin.py
@router.put("/workflows/{code}/config")                              # edit one workflow's config (file + DB)
def workflow_config(code: str, config: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return workflow.save_config(db, code, config)

# backend/controller/outfit_render.py — new_maid jobs (global_maids, new_maids, era_maids) get:
    "hires": workflow.active(db, "maid_base").get("config")          # hi-res settings of the first picture
# outfit jobs (enqueue) get:
    "pass_hires": workflow.active(db, "pass_25d").get("config")      # hi-res settings of the 2.5D pass

# backend/worker/render.py
def _hires(g: dict, cfg: dict | None, sampler: str = "8") -> dict | None:   # second pass at a bigger size (owner 11-29)
    if not cfg or not cfg.get("hires_scale"):                        # not configured: one pass as before
        return None
    g["50"] = {"class_type": "LatentUpscaleBy", "inputs": {"samples": [sampler, 0],
               "upscale_method": cfg["hires_upscale_method"], "scale_by": cfg["hires_scale"]}}   # bigger latent
    g["51"] = {"class_type": "KSampler", "inputs": {**{k: v for k, v in g[sampler]["inputs"].items() if k not in ("latent_image", "denoise")},
               "latent_image": ["50", 0], "denoise": cfg["hires_denoise"]}}   # same model, seed, steps; low strength
    g["9"]["inputs"]["samples"] = ["51", 0]                          # decode the second pass
    return {"step": "hires", "scale": cfg["hires_scale"], "denoise": cfg["hires_denoise"], "method": cfg["hires_upscale_method"]}

# new_maid_graph(job): after the prompt lines -> hs = _hires(g, job.get("hires"))
# style_graph(...): after the KSampler update -> hs = _hires(sg, job.get("pass_hires"))
# run_one: steps.append(hs) when set; record and asset width/height = the real picture size (PIL), not 832/1216
```

## 設定頁
- 每張 workflow 卡片多一個「config」的 JSON 編輯框，加「儲存」按鈕。按下去呼叫 `PUT /workflows/{code}/config`，同時寫入 repo 檔和 DB。
- JSON 格式不對時，顯示錯誤、不送出。

## 已核准的 5 位重做（script/maid_hires_redo.py）
- 每位拿她最新一張已核准的圖 → 像素放大 2 倍 → Anima 低強度重畫，強度用設定裡的 0.45，文字用她圖檔紀錄裡的 pass_prompt → 登錄成新的**待審**素材。舊圖保留，不刪也不退回。
- 經 gpu_mgmt，卡用 style_25d.json 指定的 ai-02/2。
- 這 5 張是 2.5D 圖再重畫一次，沒有經過 3D 素體。照「每張都要 3D」的規定，3D 要等新女僕的 3D 流程定案後再補，由 05 主導。

## 驗證
改完後：
1. 透過 API 產 1 位新女僕，確認是 1664×2432，紀錄裡有 hires 這一步。
2. 在設定頁把 hires_denoise 改成 0.4，確認 repo 檔和 DB 都更新了，再改回 0.45。
3. 5 位重做的圖全部看過全尺寸，傳到 Mac。
4. worker 要重啟才會載入新程式，等佇列清空後由我重啟（照之前的做法）。
