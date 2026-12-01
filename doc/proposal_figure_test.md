# 提案：信長 A/B 測試所需的程式（也是人物產圖系統的第一步）

狀態：等 owner go。go 之前不改程式、不寫設定、不送 GPU。

## 要 owner 在 myrealm_07 這個 session 直接說 go 的有 4 件
1. 用 API 寫入兩個設定 `figure_prompt` 和 `figure_negative`，文字是 05 轉來的定稿。
2. 改下面 4 個檔。
3. 重啟 render worker，讓新程式生效。
4. 送 A、B 兩個工作，各產 1 張：信長正面，`base_male_idle`，yaw 0。

## 不需要 migration
- 人物圖登記成 asset 時，kind 是 `figure`。
- 是誰的圖記在 `origin = {figure: {era, id}}`，origin 本來就是 JSONB 欄位。
- 之後要做「時代 → 人物分頁」的張數統計時，再另外提 `figure_code` 欄位的 migration。

## 1. backend/worker/render.py

```python
def _no_lora(g: dict) -> None:                                      # owner 11-30: figures may run without the maid LoRA
    g["8"]["inputs"]["model"] = ["1", 0]                             # KSampler takes the Anima unet directly
    del g["4"]                                                       # drop LoraLoaderModelOnly (mymaid25d)
```

`head_keep_pass` gets one more parameter, `lora`. Only these two lines change:
```python
def head_keep_pass(pic, words, neg, wf, seed, size, tag, outfit=None, lora: bool = True):   # lora False: no maid LoRA
    ...
    g = template("new_maid")                                         # Anima + mymaid25d LoRA
    if not lora:                                                     # figure test B (owner 11-30)
        _no_lora(g)                                                  # before _hires: the hi-res pass copies node 8's model
```

New function. Its flow is the same as `run_poses`; only the base picture and the folder differ:
```python
def run_figure(job: dict) -> None:                                   # kind "figure" (owner 11-30): one era figure, 3D-controlled
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # negative extra, as maids
    pw, hw, ps = job["pose_3d"], job["pass_25d_head"], job["set"]   # AnyPose, head-kept 2.5D, stand set
    lo = job.get("lora") or {"base": True, "pass_25d": True}         # which steps load the maid LoRA (A/B test)
    c = {**pw["config"], **ps["pose"]}                               # base_{gender}_idle / Idle_Armature / 1
    d = asset.root() / "figures" / job["era"] / job["figure_id"]; d.mkdir(parents=True, exist_ok=True)   # his folder
    g = new_maid_graph(job)                                          # Anima txt2img with the figure prompt
    if not lo["base"]:                                               # A and B: no maid LoRA in the base picture
        _no_lora(g)
    seed = random.randint(1, 2**31 - 1); g["8"]["inputs"]["seed"] = seed
    hs = _hires(g, job.get("hires"))                                 # same hi-res as a maid's first picture
    g["10"]["inputs"]["filename_prefix"] = f"figure_{job['id']}_base"
    o = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {}}, WAIT_S)   # same kind as new_maid
    base = gpu_mgmt.fetch(_first(o))                                 # image 1 of AnyPose
    (d / f"figure_{job['id']}_base.png").write_bytes(base)           # kept; not an asset (not 3D-controlled)
    s0 = {"step": "txt2img", "gpu_job_id": o.get("job_id"), "seed": seed, "lora": lo["base"], "workflow": g,
          **({"hires": hs} if hs else {})}
    neg = f"{job['negative']}, {st['negative_extra']}"
    for yaw in job.get("yaws") or ps["yaws"]:                        # test: [0]; normal: -45, 0, 45
        s = random.randint(1, 2**31 - 1)
        tag = f"figure_{job['id']}_{ps['code']}_{yaw}"
        body = body3d.render(c["model"].format(gender=job["gender"]), c["animation"], c["frame"], yaw,
                             c["width"], c["height"])               # glb id + sha256 + pose; wrong sha256 = job failed
        posed, s1 = pose_3d(base, body, pw, s, tag, "", job["outfit"])   # pose + angle from the 3D body, outfit words
        fin, s2 = head_keep_pass(posed, job["prompt"], neg, hw, s + 1, (c["width"], c["height"]), tag,
                                 job["outfit"], lo["pass_25d"])      # A: LoRA on, B: off
        fin, s3 = trim_rim(posed, fin, pw, tag); s2.append(s3)       # no white rim
        p = d / f"{tag}.png"; p.write_bytes(fin)
        with Image.open(p) as im:
            W, H = im.size
        variant = f"{ps['code']}_{yaw}"                              # stand_0
        p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "figure",
            "era": job["era"], "figure_id": job["figure_id"], "variant": variant, "lora": lo, "prompt": job["prompt"],
            "negative": neg, "outfit": job["outfit"], "seed": s, "width": W, "height": H, "body3d": body,
            "steps": [s0, s1, *s2], "created_at": int(time.time() * 1000)}, ensure_ascii=False, indent=1), encoding="utf-8")
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                       json={"path": str(p), "kind": "figure", "prompt": job["prompt"], "variant": variant,
                             "figure": {"era": job["era"], "id": job["figure_id"]},   # whose picture (origin)
                             "model": "anima" + ("+mymaid25d" if lo["base"] else "") + "+anypose+pose3d+head25d"
                                      + ("+mymaid25d" if lo["pass_25d"] else "") + "+hires",
                             "seed": s, "style": "figure25d", "width": W, "height": H,
                             "gpu_job_id": s2[0]["gpu_job_id"]})     # pending; local -> S3 -> DB
        r.raise_for_status()
        log.info("job %s (figure) %s: %s registered", job["id"], job["figure_id"], variant)
```

Add one line to `run_one`: `if kind == "figure": return run_figure(job)`.

## 2. backend/controller/outfit_render.py

```python
def figures(db, era_code: str, figure_ids: list[str], yaws: list[int] | None = None,
            lora: dict | None = None) -> dict:                       # owner 11-30: era figures, 3D-controlled
    """One job per figure. Words only from era.json (look.<gender>.*.en, traits.normal.inner.en) and the
    settings figure_prompt / figure_negative; anything missing = 400, nothing queued."""
    path = ERAS / era_code / "era.json"                              # the template, as era_maids reads it
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    e = json.loads(path.read_text(encoding="utf-8"))
    by_id = {f["id"]: f for f in (e.get("universe") or {}).get("figure") or []}   # figures of this era
    ps = next(s for s in _g("poses/pose_sets.json")["pose_sets"] if s["code"] == "stand")   # stand + front (owner 11-29)
    prompt, neg = setting.get(db, "figure_prompt"), setting.get(db, "figure_negative")   # owner's text (settings)
    lacking, todo = [], []
    for fid in figure_ids:
        f = by_id.get(fid) or {}
        g = f.get("gender") or ""                                    # male / female
        t = f.get("traits") or {}
        look = ", ".join(f"{k.replace('_', ' ')}: {v['en']}"         # "eye color: dark brown, almost black"
                         for k, v in ((t.get("look") or {}).get(g) or {}).items()
                         if isinstance(v, dict) and v.get("en") and v["en"].lower() != "none")   # skip empty / none
        outfit = (((t.get("normal") or {}).get("inner")) or {}).get("en") or ""   # his outfit, as written
        if not (f and g and look and outfit):                        # never invent words
            lacking.append(fid); continue
        todo.append((f, g, look, outfit))
    if lacking:
        raise AppError(400, "figure.missing_data", f"這些人物缺性別、外觀或服裝：{', '.join(lacking)}")
    jobs = []
    for f, g, look, outfit in todo:
        jobs.append(_push({"id": str(uuid7()), "kind": "figure", "era": era_code, "figure_id": f["id"], "gender": g,
                           "prompt": prompt.format(gender=g, look=look, outfit=outfit), "negative": neg,
                           "hires": workflow.active(db, "maid_base").get("config"),   # same hi-res as maids
                           "set": ps, "yaws": yaws, "lora": lora,    # None = every yaw of the set, LoRA as maids
                           "outfit": {"words": outfit, "photo": None, "worn": True},   # base already wears it: no image 3
                           **_three_d(db)}))                          # AnyPose + head-kept 2.5D workflows
    return {"queued": jobs}
```
`GROUPS["custom"]` 加上 `"figure"`，讓進度條也算到人物工作。

## 3. backend/router/era.py

```python
class FiguresIn(BaseModel):                                          # figures of one era to draw
    figure_ids: list[str] = Field(..., min_length=1, max_length=20)  # era.json universe.figure ids
    yaws: list[int] | None = None                                    # e.g. [0] for a test; None = the stand set
    lora: dict[str, bool] | None = None                              # {"base", "pass_25d"}; None = as maids


@admin_router.post("/eras/{code}/figures/render")                     # 3D-controlled pictures of these figures, pending
def figures_render(code: str, body: FiguresIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.figures(db, code, body.figure_ids, body.yaws, body.lora)   # one controller call
```

## 4. backend/router/asset.py 和 backend/controller/asset.py

```python
    figure: dict | None = None                                       # kind figure: {era, id} (owner 11-30)
```
```python
    if data["kind"] == "figure" and data.get("figure"):              # drawn by the worker: whose picture
        f = data["figure"]
        return {"figure": {"era": str(f.get("era")), "id": str(f.get("id"))}}
```
這段放在 `origin()` 裡，`HISTORY_KINDS` 那一段的前面。

## 測試（全部 go 之後）
- A：`POST /admin/eras/honnoji_1582/figures/render`
  `{"figure_ids":["VIHGpVOqoQeI"],"yaws":[0],"lora":{"base":false,"pass_25d":true}}`
- B：同上，但 `"lora":{"base":false,"pass_25d":false}`
- 兩張我都先在 100% 大小下檢查，然後 scp 到 `ms:~/Downloads/`，再回報檔名。
