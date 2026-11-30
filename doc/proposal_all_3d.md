# 提案：每一張女僕圖都經過 3D 素體控制（worker）

2026-11-29 myrealm_07。老闆規定：「Every pic must use 3d model to control」、「only male and female base」、「all must use 3d」。
05 已同意由我改 worker；05 的要求（body3d 紀錄、workflow 檔、快取路徑）都放進來了。

## 已驗證的做法（合照測試，老闆看過 ap_sheet.png）
- AnyPose 合併模型：image 1 = 女僕的圖，image 2 = 素體 3D 渲染。角度、手腳照 3D 走，本人、衣服、配件保住。
- 接著做保護頭部的 2.5D：FaceSegment 保頭，身體 0.55，加 RMBG 去背。
- 最後做 hi-res：潛空間放大 2 倍，0.45，整張重畫。6 位重做時都保住了本人。
- 不能用的做法：Qwen 合成（身體朝向不照 3D）、Anima 姿勢控制、深度圖、整張 0.55 的 2.5D（會改髮型）。

## 每種圖的新流程
| 圖 | 現在 | 改成 |
|---|---|---|
| 新女僕第一張（new_maid、不屬於 era、era 女僕） | Anima 生成（＋hires） | Anima 生成 → **AnyPose（素體正面）** → 保頭 2.5D → hires |
| 換服裝（outfit） | Qwen 換衣 → 整張 2.5D（＋hires） | Qwen 換衣 → **AnyPose（素體正面）** → 保頭 2.5D → hires |
| 合照（team） | 文字轉身 → 2.5D → 貼圖 | 原圖 → **AnyPose（素體，角度照版面那一格）** → 保頭 2.5D → hires → 貼圖 → 輕 2.5D |
- 不管前面哪一步，hi-res 一律在**最後**只做一次。所以 maid_base_anima 的 hires 關掉（hires_scale 改 0），改用 head_keep_25d 的 config。
- AnyPose 的輸出是 832×1216，所以 hi-res 一定要放最後。
- 素體：女僕一律用 `base_female`。之後的男性角色用 `base_male`。

## 檔案
```
backend/data/workflows/pose_anypose.json    新  step "pose_3d"，body3d true；anypose 的 unet、文字（來源 pose_edit_probe.json anypose）、gpu ai-02/1
                                                config {"animation": "Walking_Armature", "frame": "CLOSE", "body_yaw": 0, "width": 832, "height": 1216}
backend/data/workflows/head_keep_25d.json   新  step "pass_25d_head"，body3d true；new_maid.json + head_keep + RMBG，gpu 照 style_25d.json
                                                config {"denoise": 0.55, "hires_scale": 2.0, "hires_denoise": 0.45, "hires_upscale_method": "bislerp"}
backend/data/workflows/active.json          改  + "pose_3d": "pose_anypose", "pass_25d_head": "head_keep_25d"
backend/data/workflows/maid_base_anima.json 改  config.hires_scale 改 0（hires 只在最後做一次）
backend/helper/body3d.py                    新  素體渲染＋快取：ASSET_ROOT/models3d/renders/<id>/<animation>_<frame>_<yaw>.png，旁邊放 .json
                                                glb 用 models3d.json 的 id 取檔並核對 sha256，不符就丟錯
backend/worker/render.py                    改  + pose_3d()、head_keep_pass()；run_one、run_team 改走新流程；.json 紀錄加 body3d
backend/controller/outfit_render.py         改  job 帶 pose_3d、pass_25d_head 的 workflow config（4 個排工作的地方 + team）
backend/data/global/poses/team_layouts.json 改  每一格加 body_yaw（左 -35、中 0、右二 35、最右 35）；畫布加大成 1728×3072
script/rift_3d_render.py                    不改（已有 CLOSE；worker 經 gpu_mgmt pyscript blender=true 呼叫 repo 這一份）
```

## 程式（重點）
```python
# backend/helper/body3d.py
def render(model_id: str, animation: str, frame: str, body_yaw: float, w: int, h: int) -> dict:
    """The base body render for one pose; cached. Raises if the glb is not in models3d.json or its sha256 differs."""
    m = _entry(model_id)                                             # models3d.json entry, else ValueError
    glb = asset.root() / m["path"]
    if sha256_of(glb) != m["sha256"]:                                # never render an unknown body
        raise ValueError(f"body3d sha256 mismatch: {model_id}")
    d = asset.root() / "models3d" / "renders" / model_id; d.mkdir(parents=True, exist_ok=True)
    stem = f"{animation}_{frame}_{body_yaw:g}"                       # e.g. Walking_Armature_CLOSE_35
    png, rec = d / f"{stem}_rgba.png", d / f"{stem}.json"
    if png.is_file() and rec.is_file() and json.loads(rec.read_text())["sha256"] == m["sha256"]:
        return json.loads(rec.read_text())                           # cached
    o = gpu_mgmt.run("pyscript", {"script": str(RENDER), "blender": True, "out_dir": str(d),
                     "args": [str(glb), str(d), stem, animation, frame, str(w), str(h), "0", "0", "0", str(body_yaw)]},
                     WAIT_S, gpu_id="ai-02/3")                       # Blender on the image card
    r = {"id": model_id, "sha256": m["sha256"], "animation": animation, "frame": frame, "camera": {"w": w, "h": h},
         "body_yaw": body_yaw, "render": {"gpu_job_id": o.get("job_id"), "file": str(png)}}
    rec.write_text(json.dumps(r, ensure_ascii=False, indent=1)); return r   # the body3d record

# backend/worker/render.py
def pose_3d(src_png: bytes, body: dict, wf: dict) -> bytes:          # AnyPose: her picture takes the base body's pose and angle
    g = anypose_graph(wf)                                            # outfit_edit graph + AnyPose unet + its own words + 2511 reference method
    o = gpu_mgmt.run(wf["gpu_kind"], {"workflow": g, "images": {"ap_person.png": b64(card(src_png)),
                     "ap_pose.png": b64(on_white(body["render"]["file"]))}}, WAIT_S, gpu_id=wf["gpu_id"])
    return gpu_mgmt.fetch(_first(o))

def head_keep_pass(png: bytes, words: str, neg: str, cfg: dict) -> bytes:   # 2.5D with the head kept, then hi-res, cut out
    g = template("new_maid"); ... FaceSegment mask -> SetLatentNoiseMask -> KSampler(cfg["denoise"]) -> _hires(g, cfg) -> RMBG
# run_one: after the first picture (new_maid) or the edit (outfit):
#   body = body3d.render("base_female", **job["pose_3d"])            # raises -> job failed, reason kept in render:outfit:failed
#   png = pose_3d(png, body, job["pose_3d_wf"]); png = head_keep_pass(png, words, neg, job["pass_25d_head"])
#   record["body3d"] = body; steps += [{"step": "pose_3d", ...}, {"step": "pass_25d_head", ...}, {"step": "hires", ...}]
# run_team: each slot -> body3d.render("base_female", body_yaw=slot["body_yaw"], ...) -> pose_3d(her approved picture) -> head_keep_pass -> paste -> light 2.5D
```

## 時間（每張大約）
- 素體渲染：只有第一次要跑（約 1 分鐘），之後用快取。
- AnyPose：約 30 秒。
- 保頭 2.5D 加 hires：約 1.5 分鐘。
- 新女僕從大約 4 分鐘變成大約 6 分鐘，合照（4 人）大約 8～10 分鐘。

## 驗證（改完後我做）
1. 用 API 各跑 1 次：新女僕、換服裝、合照。讀回 .json 的 body3d 和 steps、DB 素材（尺寸、S3），看過全尺寸後傳到 Mac。
2. 故意給一個錯的 id，確認工作失敗，而且失敗原因有記下來。
3. 重啟 worker 前先等佇列清空。重啟照之前的方式，由我執行。

## 老闆 11-29 追加（記下）：每位女僕和每個 rift 都要「兩側」的角度組
- 原話：「every maid and rift need to have these, from both sides」。
- 每位女僕、每個 rift 都要有一組 3 張：正面（0°）、朝畫面左、朝畫面右，全部從 3D 素體出發，並且是高解析度。
  - 女僕用女性素體；rift 照性別用男性或女性素體。
- 存法和其他角色圖一樣：本機 + S3 + DB/json。
- 角度數字放在 config 裡，現在是 35°，可以調。
