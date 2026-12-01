# 提案 v2：時代人物（universe.figure）產圖：3D base → AnyPose → 2.5D

狀態：等 owner go。go 之前不改程式、不寫設定、不送 GPU 工作。
資料來源：08 已寫好 `eras/<code>/era.json` 的 `universe.figure[]`：
- `traits.look.<gender>.*` 每欄都有 `{en, ja, zh_tw, zh_cn}`；
- `traits.normal = {suit: false, inner: {4 種語言}}`。

## 流程（一位人物 = 一個工作）
1. **底圖**：Anima txt2img，用 `figure_prompt` 和 `figure_negative`（owner 已同意的文字）加 hires。
   - 這張只當 AnyPose 的 image 1，留檔但不登記成素材。
2. **3D 身體**：每個角度跑一次 `body3d.render("base_<gender>_idle", "Idle_Armature", "1", yaw)`。
   - 記錄 glb id、sha256、動作、frame、yaw。
3. **AnyPose**：用現有的 `pose_3d`，帶服裝文字 `normal.inner.en`。底圖已經穿著，所以不加 image 3。
4. **2.5D**：用現有的 `head_keep_pass`，同樣帶服裝文字，再接 hires 和 RMBG。之後跑 `trim_rim`。
5. **存檔**：`ASSET_ROOT/figures/<era>/<figure_id>/`，每張旁邊放一份 .json，記錄所有步驟。
   - 登記成素材：kind `figure`、`figure_code`、variant `stand_<yaw>`，狀態 pending。
   - 存的順序：本機 → S3 → DB。
6. **女僕 LoRA（mymaid25d）**由請求帶入 `lora`：
   - `"head_only"`（A）：只有 2.5D 那一步載入 LoRA。
   - `"none"`（B）：整條流程都不用 LoRA。
   - 請求沒帶時，用設定 `figure_lora`。

## 測試（go 之後）
1. 用 `PUT /admin/settings/figure_prompt` 和 `PUT /admin/settings/figure_negative` 寫入 owner 同意的文字。
   - `figure_lora` 先寫 `"none"`，A/B 測完由 owner 定。
2. 跑 migration 0034（先跑 migration 再改 model），重啟 worker（要 owner OK）。
3. 送兩個請求：`POST /admin/eras/honnoji_1582/figures/render`
   - A：`{"figure_ids":["VIHGpVOqoQeI"],"yaws":[0],"lora":"head_only"}`
   - B：`{"figure_ids":["VIHGpVOqoQeI"],"yaws":[0],"lora":"none"}`
4. 我在 100% 大小下檢查兩張，再 scp 到 `ms:~/Downloads/`，並回報檔名和每張的 glb、sha256、pose。

## 檔案
```
backend/migrations/versions/0034_asset_figure_code.py   新增
backend/model/asset.py                                  改：figure_code 欄位＋索引
backend/controller/asset.py                             改：FIELDS 加 figure_code
backend/router/asset.py                                 改：AssetIn.figure_code
backend/controller/era_figure.py                        新增：檢查資料、組 prompt、排工作
backend/router/era.py                                   改：POST /admin/eras/{code}/figures/render
backend/controller/outfit_render.py                     改：GROUPS 把 figure 算進自訂組（進度條）
backend/worker/render.py                                改：run_figure、_no_lora、head_keep_pass 的 lora 參數、run_one 分派
doc/admin_managed.md                                    改：figure_prompt / figure_negative / figure_lora
```
admin 的「時代 → 人物分頁」等測試通過後另外提案，這一版只有 API。

### 1. backend/migrations/versions/0034_asset_figure_code.py（新增）
```python
"""game.asset.figure_code (owner 11-30: every scene page needs its figures).
The era.json universe.figure id (12 letters) this picture shows; NULL = not a figure picture."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0034"                                               # this migration
down_revision: Union[str, None] = "0033"                             # after asset.outfit_code
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset ADD COLUMN figure_code text")  # not an FK: figures live in era.json, not a table
    op.execute("CREATE INDEX ix_asset_figure_code ON game.asset (figure_code) WHERE figure_code IS NOT NULL")   # his pictures


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_asset_figure_code")               # index first
    op.execute("ALTER TABLE game.asset DROP COLUMN figure_code")     # then the column
```

### 2. backend/model/asset.py（加在 outfit_code 下一行）
```python
    figure_code: Mapped[Optional[str]] = mapped_column(Text)       # era.json universe.figure id on this picture, NULL = not a figure (0034)
```

### 3. backend/controller/asset.py
```python
FIELDS = ("kind", "maid_id", "outfit_id", "mansion_id", "model", "seed", "prompt", "style", "variant",
          "width", "height", "gpu_job_id", "outfit_kind", "outfit_code", "figure_code")   # + figure_code (0034)
```
`origin()` 不改：kind `figure` 已經在 HISTORY_KINDS 裡，不需要指定擁有者。

### 4. backend/router/asset.py（AssetIn 加一行）
```python
    figure_code: str | None = Field(None, pattern=r"^[A-Za-z]{12}$")   # kind figure: the era.json figure id (0034)
```

### 5. backend/controller/era_figure.py（新增）
```python
"""Pictures of an era's figures (owner 11-30): one job per figure, drawn by worker/render.py run_figure through the
3D base body (AnyPose + head-kept 2.5D). Words come only from era.json and the settings; missing data = 400."""
from __future__ import annotations                                   # type hints as text

import json                                                          # era.json
from pathlib import Path                                             # files

from uuid_utils.compat import uuid7                                  # job ids

from controller import setting, workflow                             # prompt templates, active workflows
from controller.outfit_render import ERAS, _g, _push, _three_d       # era.json folder, global files, the queue, 3D workflows
from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Era, EraRepo                                   # the era must exist (reads through EraRepo)

LORA = ("head_only", "none")                                         # where the maid LoRA (mymaid25d) is used


def _look(look: dict) -> str:                                        # "field: en" for every filled field (owner 11-30)
    out = []                                                         # the parts
    for k, v in look.items():                                        # age, height, figure, face ...
        en = (v or {}).get("en", "").strip() if isinstance(v, dict) else ""   # the English word(s)
        if en and en.lower() != "none":                              # empty or "none": skipped
            out.append(f"{k.replace('_', ' ')}: {en}")               # e.g. "eye shape: long narrow phoenix eyes"
    return ", ".join(out)                                            # one line for {look}


def render(db, era_code: str, figure_ids: list[str], yaws: list[int] | None, lora: str | None) -> dict:
    path = ERAS / era_code / "era.json"                              # the template, as era_maids reads it
    if EraRepo(db).by_code(Era, era_code) is None or not path.is_file():
        raise AppError(404, "era.not_found", "沒有這個時代")
    e = json.loads(path.read_text(encoding="utf-8"))                 # the era
    by_id = {f["id"]: f for f in (e.get("universe") or {}).get("figure") or []}   # this era's figures
    lora = lora or setting.get(db, "figure_lora")                    # request (A/B test) or the setting
    if lora not in LORA:
        raise AppError(400, "figure.bad_lora", "lora 只能是 head_only 或 none")
    ps = next(s for s in _g("poses/pose_sets.json")["pose_sets"] if s["code"] == "stand")   # stand + front (owner 11-29)
    ys = yaws or ps["yaws"]                                          # e.g. [0] for a test; default -45, 0, 45
    if any(y not in ps["yaws"] for y in ys):                         # only the set's angles
        raise AppError(400, "figure.bad_yaw", f"角度只能是 {ps['yaws']}")
    prompt, neg = setting.get(db, "figure_prompt"), setting.get(db, "figure_negative")   # owner's text (settings)
    todo, lacking = [], []                                           # ready figures, ids with missing data
    for fid in figure_ids:
        f = by_id.get(fid)                                           # None: not in this era
        g = (f or {}).get("gender")                                  # male / female
        t = (f or {}).get("traits") or {}
        look = _look((t.get("look") or {}).get(g or "", {}))         # his look words
        n = t.get("normal") or {}                                    # his outfit (template: like the maids)
        outfit = ((n.get("inner") or {}).get("en") or "").strip() if not n.get("suit") else ""   # suit=true: not supported yet
        if not f or g not in ("male", "female") or not look or not outfit:
            lacking.append(fid); continue                            # never invent words
        todo.append((f, g, look, outfit))
    if lacking:                                                      # nothing queued when one lacks data
        raise AppError(400, "figure.missing_data", f"這些人物缺性別、英文外觀或服裝：{', '.join(lacking)}")
    jobs = []
    for f, g, look, outfit in todo:
        jobs.append(_push({"id": str(uuid7()), "kind": "figure", "era": era_code, "figure_id": f["id"], "gender": g,
                           "prompt": prompt.format(gender=g, look=look, outfit=outfit), "negative": neg,
                           "outfit": {"words": outfit, "photo": None, "worn": True},   # base picture wears it: no image 3
                           "set": {**ps, "yaws": ys}, "lora": lora,  # angles of this request; where the maid LoRA goes
                           "hires": workflow.active(db, "maid_base").get("config"),   # same hi-res as a maid's first picture
                           **_three_d(db)}))                         # AnyPose + head-kept 2.5D workflows
    return {"queued": jobs}
```

### 6. backend/router/era.py
```python
from controller import era, era_figure, era_review                   # + era_figure (owner 11-30)


class FigureRenderIn(BaseModel):                                     # figures of one era to draw
    figure_ids: list[str] = Field(..., min_length=1, max_length=20)  # era.json universe.figure ids
    yaws: list[int] | None = None                                    # None = every angle of the stand set
    lora: Literal["head_only", "none"] | None = None                 # None = setting figure_lora


@admin_router.post("/eras/{code}/figures/render")                    # 3D-controlled pictures of these figures, pending
def figures_render(code: str, body: FigureRenderIn, db: Session = Depends(get_db)) -> dict:
    return era_figure.render(db, code, body.figure_ids, body.yaws, body.lora)   # HTTP only: one controller call
```

### 7. backend/controller/outfit_render.py
```python
GROUPS = {"maid": ("new_maid", "outfit"), "custom": ("poses", "team", "figure")}   # + figure (owner 11-30): progress bar
```

### 8. backend/worker/render.py
```python
def _no_lora(g: dict) -> dict:                                       # owner 11-30 test B: Anima without the maid LoRA
    g.pop("4", None)                                                 # LoraLoaderModelOnly (mymaid25d)
    g["8"]["inputs"]["model"] = ["1", 0]                             # the sampler takes the plain model
    return g
```
`head_keep_pass` 多一個參數 `lora: bool = True`。在 `g = template("new_maid")` 的下一行加：
```python
    if not lora:                                                     # figure test B: no maid LoRA in the 2.5D step
        _no_lora(g)
```
新增 `run_figure`：
```python
def run_figure(job: dict) -> None:                                   # kind "figure" (owner 11-30): one figure, every yaw
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # negative extra
    pw, hw, ps = job["pose_3d"], job["pass_25d_head"], job["set"]   # AnyPose, head-kept 2.5D, stand set
    c = {**pw["config"], **ps["pose"]}                               # base_{gender}_idle / Idle_Armature / 1
    d = asset.root() / "figures" / job["era"] / job["figure_id"]; d.mkdir(parents=True, exist_ok=True)
    g = new_maid_graph(job)                                          # Anima txt2img with the figure prompt
    if job["lora"] == "none":                                        # B: no maid LoRA anywhere
        _no_lora(g)
    seed = random.randint(1, 2**31 - 1); g["8"]["inputs"]["seed"] = seed
    hs = _hires(g, job.get("hires"))                                 # hi-res second pass (same as a maid's first picture)
    g["10"]["inputs"]["filename_prefix"] = f"figure_{job['id']}_base"
    o = gpu_mgmt.run("comfyui_image", {"workflow": g, "images": {}}, WAIT_S)   # same kind as new_maid
    base = gpu_mgmt.fetch(_first(o))                                 # image 1 of AnyPose
    (d / f"figure_{job['id']}_base.png").write_bytes(base)           # kept, never registered (not 3D-controlled)
    s0 = {"step": "txt2img", "gpu_job_id": o.get("job_id"), "seed": seed, "lora": job["lora"], "workflow": g,
          **({"hires": hs} if hs else {})}
    neg = f"{job['negative']}, {st['negative_extra']}"
    for yaw in ps["yaws"]:                                           # e.g. [0] or -45, 0, 45
        s = random.randint(1, 2**31 - 1)
        tag = f"figure_{job['id']}_{ps['code']}_{yaw}"
        body = body3d.render(c["model"].format(gender=job["gender"]), c["animation"], c["frame"], yaw,
                             c["width"], c["height"])               # glb id + sha256 + pose; raises on a wrong sha256
        posed, s1 = pose_3d(base, body, pw, s, tag, "", job["outfit"])   # pose and angle from the 3D body + outfit words
        fin, s2 = head_keep_pass(posed, job["prompt"], neg, hw, s + 1, (c["width"], c["height"]), tag, job["outfit"],
                                 lora=job["lora"] == "head_only")   # A: maid LoRA here only; B: none
        fin, s3 = trim_rim(posed, fin, pw, tag); s2.append(s3)       # no white rim
        p = d / f"{tag}.png"; p.write_bytes(fin)
        with Image.open(p) as im:
            W, H = im.size
        variant = f"{ps['code']}_{yaw}"                              # stand_0 ...
        p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "figure",
            "era": job["era"], "figure_id": job["figure_id"], "variant": variant, "prompt": job["prompt"],
            "negative": neg, "outfit": job["outfit"], "lora": job["lora"], "seed": s, "width": W, "height": H,
            "body3d": body, "steps": [s0, s1, *s2], "created_at": int(time.time() * 1000)}, ensure_ascii=False, indent=1),
            encoding="utf-8")                                        # every id and setting of this picture
        model = "anima" + ("" if job["lora"] == "none" else "+mymaid25d@head") + "+anypose+pose3d+head25d+hires"
        r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                       json={"path": str(p), "kind": "figure", "figure_code": job["figure_id"], "variant": variant,
                             "prompt": job["prompt"], "model": model, "seed": s, "style": f"figure_{job['lora']}",
                             "width": W, "height": H, "gpu_job_id": s2[0]["gpu_job_id"]})   # pending; local -> S3 -> DB
        r.raise_for_status()
        log.info("job %s (figure) %s: %s registered", job["id"], job["figure_id"], variant)
```
`run_one` 開頭加：
```python
    if kind == "figure":                                             # an era figure (owner 11-30)
        return run_figure(job)
```
