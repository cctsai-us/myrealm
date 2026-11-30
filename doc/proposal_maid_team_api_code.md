# 合照 API：完整程式提案（等老闆說可以才改）

2026-11-29 myrealm_07。老闆已定：版面放 `backend/data/global/poses/`；存法和女僕一樣
（本機存檔 → API 複製到 S3 → DB 那筆記 S3 key）。現有程式：`worker/render.py` 存檔 → `POST /admin/assets`
→ `controller/asset.py:register()` 先 `to_s3()` 再寫 `game.asset`（storage=s3、s3_key）。這條路照用，不另寫。
缺的只有：asset 表不收 kind `team`（`ck_asset_kind`、`ck_asset_owner`，0013）→ 要一個 migration。
05 已同意：我只新增，不改它的行（它那 8 張圖跑完前不重啟 worker；重啟由老闆做）。

## 檔案
```
backend/data/global/poses/team_layouts.json       新  版面 + 轉身文字（從 facedetailer_ipadapters.json 的 TEST ONLY 搬來）
backend/migrations/versions/0026_asset_team.py    新  asset kind 加 'team'（沒有 owner 欄位，4 位女僕記在 origin）
backend/helper/team_compose.py                    新  貼圖（腳本和 worker 共用）
backend/controller/asset.py                       改  origin()：team 記 4 位女僕＋版面
backend/router/asset.py                           改  AssetIn 加 team 欄位
backend/controller/outfit_render.py               改  + team_layouts()、team()
backend/router/maid.py                            改  + GET /admin/team-layouts、POST /admin/maids/team
backend/worker/render.py                          改  + run_team()；run_one 開頭分流
script/maid_team_compose.py                       改  貼圖改 import helper（不重複）
web/apps/admin/src/app/[locale]/assets/page.tsx   改  第 4 列「合照」＋合照待審清單
web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,en,ja}.json  改  新字
backend/data/global/facedetailer_ipadapters.json  改  刪 rift_3d.maid_team_turn_try（已搬走）
```

## 1. backend/data/global/poses/team_layouts.json
```json
{"team_layouts": [{"code": "team4_front",
   "name": {"en": "Team of 4", "ja": "4人チーム", "zh_tw": "四人隊伍", "zh_cn": "四人队伍"},
   "width": 864, "height": 1536, "background": "#FFFFFF", "denoise": 0.3,
   "slots": [{"x": 0.15, "y": 0.72,  "h": 0.90, "crop": 1.0, "z": 2},
             {"x": 0.45, "y": 0.855, "h": 1.35, "crop": 1.0, "z": 4},
             {"x": 0.74, "y": 0.705, "h": 0.85, "crop": 1.0, "z": 3},
             {"x": 0.90, "y": 0.68,  "h": 0.78, "crop": 1.0, "z": 1}]}],
 "team_turns": [
   {"code": "to_picture_right", "name": {"en": "Turn right", "ja": "右向き", "zh_tw": "朝右", "zh_cn": "朝右"},
    "prompt": "Turn this same girl's body and face slightly, about 20 degrees, to her left. Keep the same face, expression, hairstyle, hair accessories, outfit, colors, body build and art style. Plain white background, whole body visible."},
   {"code": "to_picture_left", "name": {"en": "Turn left", "ja": "左向き", "zh_tw": "朝左", "zh_cn": "朝左"},
    "prompt": "Turn this same girl slightly, about 20 degrees, so that her body and face point toward the left edge of the picture. Keep the same face, expression, hairstyle, hair accessories, outfit, colors, body build and art style. Plain white background, whole body visible."}]}
```
（「朝右／朝左」＝畫面的右／左，就是測試時轉對的兩句。數字＝第 7 版。）

## 2. backend/migrations/versions/0026_asset_team.py
```python
"""game.asset kind 'team' (owner 11-29): one picture of 4 maids. No owner column (4 maids, not one); origin.team keeps
the maid ids and the layout code, like scene/figure keep theirs (0013)."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0026"                                               # this migration
down_revision: Union[str, None] = "0025"                             # after era.data
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps
OLD = "'full_body', 'face', 'outfit', 'exterior', 'floor_plan', 'room', 'scene', 'figure'"   # 0013's kinds


def upgrade() -> None:
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")   # one new kind
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({OLD}, 'team'))")
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # team: no owner column
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL)
          OR (kind IN ('scene', 'figure', 'team') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL))
        """)                                                         # 0013's rule + team


def downgrade() -> None:
    op.execute("DELETE FROM game.asset WHERE kind = 'team' AND status <> 'approved'")   # the guard keeps approved rows
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_owner")   # back to 0013's
    op.execute("""
        ALTER TABLE game.asset ADD CONSTRAINT ck_asset_owner CHECK (
          (kind IN ('full_body', 'face') AND mansion_id IS NULL AND outfit_id IS NULL)
          OR (kind = 'outfit' AND mansion_id IS NULL)
          OR (kind IN ('exterior', 'floor_plan', 'room') AND maid_id IS NULL AND outfit_id IS NULL)
          OR (kind IN ('scene', 'figure') AND maid_id IS NULL AND outfit_id IS NULL AND mansion_id IS NULL))
        """)                                                         # fails while approved team rows exist: on purpose
    op.execute("ALTER TABLE game.asset DROP CONSTRAINT ck_asset_kind")
    op.execute(f"ALTER TABLE game.asset ADD CONSTRAINT ck_asset_kind CHECK (kind IN ({OLD}))")
```

## 3. backend/helper/team_compose.py
```python
"""Paste 4 cut-out maids (RGBA) by a team layout (global/poses/team_layouts.json): no AI, faces unchanged (owner 11-29)."""
import io                                                            # bytes in, bytes out

from PIL import Image                                                # pictures


def paste(pics: list[bytes], lay: dict) -> bytes:                    # slot order = layout order
    W, H = lay["width"], lay["height"]                               # canvas size from the layout
    canvas = Image.new("RGBA", (W, H), lay["background"])            # background colour from the layout
    for i in sorted(range(len(lay["slots"])), key=lambda i: lay["slots"][i]["z"]):   # back to front
        s = lay["slots"][i]                                          # this slot
        im = Image.open(io.BytesIO(pics[i])).convert("RGBA")         # her cut-out
        x0, y0, x1, y1 = im.getchannel("A").getbbox()                # the figure inside her picture
        im = im.crop((x0, y0, x1, y0 + round((y1 - y0) * s["crop"])))   # top part of the figure (1.0 = whole)
        k = s["h"] * H / im.height                                   # scale to the slot height
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        canvas.alpha_composite(im, (round(s["x"] * W - im.width / 2), round(s["y"] * H - im.height / 2)))   # centre on x, y
    out = io.BytesIO(); canvas.convert("RGB").save(out, "PNG")       # flat picture
    return out.getvalue()                                            # PNG bytes
```

## 4. backend/controller/asset.py（origin() 加 3 行）
```python
    if data["kind"] == "team":                                       # 4 maids: no owner column (0026)
        t = data.get("team") or {}                                   # {maid_ids, layout}
        return {"team": {"maid_ids": [str(m) for m in t.get("maid_ids", [])], "layout": t.get("layout")}}
```
`backend/router/asset.py` AssetIn 加：`team: dict | None = None                                     # kind team: {maid_ids, layout}`

## 5. backend/controller/outfit_render.py（新增，不動現有行）
```python
TEAM = GLOBAL / "poses" / "team_layouts.json"                        # layouts + turn words (owner 11-29)


def team_layouts() -> dict:                                          # for the admin page: codes and names only
    d = json.loads(TEAM.read_text(encoding="utf-8"))                 # the file
    return {"layouts": [{"code": l["code"], "name": l["name"], "slots": len(l["slots"])} for l in d["team_layouts"]],
            "turns": [{"code": t["code"], "name": t["name"]} for t in d["team_turns"]]}


def team(db, maid_ids: list[uuid.UUID], layout: str, turns: list[str | None], player_id: uuid.UUID | None = None) -> dict:
    d = json.loads(TEAM.read_text(encoding="utf-8"))                 # layouts + turns
    lay = next((l for l in d["team_layouts"] if l["code"] == layout), None)   # the chosen layout
    if lay is None:
        raise AppError(404, "team.no_layout", "沒有這個版面")
    if len(maid_ids) != len(lay["slots"]) or len(turns) != len(lay["slots"]):   # one maid and one turn per slot
        raise AppError(400, "team.bad_count", f"這個版面要選 {len(lay['slots'])} 位女僕")
    words = {t["code"]: t["prompt"] for t in d["team_turns"]}        # turn code -> edit words
    if any(t and t not in words for t in turns):                     # unknown turn
        raise AppError(400, "team.bad_turn", "沒有這個轉向")
    pid = player.get(db, player_id, active=True).id                  # a valid player (None: the super player)
    slots = []                                                       # one per slot
    for mid, turn in zip(maid_ids, turns):
        mm = MaidRepo(db).get(mid)                                   # must be this player's
        if mm is None or mm.player_id != pid:
            raise AppError(404, "maid.not_found", "這位玩家沒有這位女僕")
        src = next(iter(sorted(asset.approved(db, maid_id=mid), key=lambda a: a.created_at, reverse=True)), None)   # newest approved
        if src is None:
            raise AppError(409, "team.no_picture", "有女僕還沒有核准的圖")
        rec = Path(src.path).with_suffix(".json")                    # her picture's record (worker writes it)
        r = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else {}
        slots.append({"maid_id": str(mid), "src": src.path, "turn": words.get(turn) if turn else None,
                      "pass_prompt": r.get("pass_prompt") or r.get("prompt") or src.prompt})   # her own 2.5D words
    neg = setting.get(db, "new_maid_negative")                       # same negative as every 2.5D pass
    return {"queued": _push({"id": str(uuid7()), "kind": "team", "layout": lay, "slots": slots,
                             "trigger": setting.get(db, "new_maid_prompt").split(",")[0].strip(),   # the LoRA trigger word
                             "pass_negative": neg})}
```

## 6. backend/router/maid.py（新增）
```python
class TeamIn(BaseModel):                                             # POST /admin/maids/team
    maid_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=8)   # slot order (the layout says how many)
    layout: str = Field(..., max_length=40)                          # team_layouts.json code
    turns: list[str | None] = Field(..., min_length=1, max_length=8) # per slot: team_turns code, or None = as is
    player_id: uuid.UUID | None = None                               # None: the super player


@admin_router.get("/team-layouts")                                   # layouts and turn choices for the page
def team_layouts() -> dict:
    return outfit_render.team_layouts()


@admin_router.post("/maids/team")                                    # one team picture of the ticked maids
def team(body: TeamIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.team(db, body.maid_ids, body.layout, body.turns, body.player_id)   # {queued: job id}
```

## 7. backend/worker/render.py（新增；run_one 開頭加 2 行）
```python
from helper import team_compose                                      # paste by the layout

HEAD_KEEP = json.loads((TEMPLATES / "pose_edit_probe.json").read_text(encoding="utf-8"))["head_keep"]   # FaceSegment, all but heads


def light_graph(job: dict, name: str, seed: int) -> dict:            # one light 2.5D pass over the whole team picture
    g = template("new_maid")                                         # Anima + mymaid25d LoRA
    g["5"]["inputs"]["text"] = job["trigger"]                        # the LoRA trigger word only
    g["6"]["inputs"]["text"] = job["pass_negative"]                  # the usual negative
    del g["7"]                                                       # start from the picture
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": name}}
    g["21"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["40"] = {"class_type": HEAD_KEEP["class_type"], "inputs": {**HEAD_KEEP["inputs"], "images": ["20", 0]}}   # every face kept
    g["41"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["21", 0], "mask": ["40", 1]}}
    g["8"]["inputs"].update(latent_image=["41", 0], denoise=job["layout"]["denoise"], seed=seed)   # 0.3 from the layout
    return g


def run_team(job: dict) -> None:                                     # kind "team": 4 maids -> one picture
    st = json.loads((TEMPLATES / "style_25d.json").read_text(encoding="utf-8"))   # the 2.5D recipe (card, denoise)
    seed, pics, steps = random.randint(1, 2**31 - 1), [], []         # one seed per job
    for i, s in enumerate(job["slots"]):                             # each maid
        src = Path(s["src"]).read_bytes()                            # her approved picture
        if not s["turn"]:                                            # as is
            pics.append(src); continue
        n = f"team_{job['id']}_{i}_src.png"                          # sent with the job
        g = outfit_graph({"prompt": s["turn"]}, n, None)             # Qwen-Image-Edit, words only
        g["8"]["inputs"]["seed"] = seed + i                          # one seed per maid
        o = gpu_mgmt.run("comfyui_edit", {"workflow": g, "images": {n: base64.b64encode(src).decode()}}, WAIT_S, gpu_id="ai-02/0")
        en = f"team_{job['id']}_{i}_edit.png"                        # then the 2.5D pass (owner rule)
        sg = style_graph({"pass_prompt": s["pass_prompt"], "pass_negative": job["pass_negative"]}, en, seed + i + 100, st)
        o2 = gpu_mgmt.run(st["kind"], {"workflow": sg, "images": {en: base64.b64encode(gpu_mgmt.fetch(o["files"][0]["url"])).decode()}},
                          WAIT_S, gpu_id=st["gpu_id"])
        pics.append(gpu_mgmt.fetch(o2["files"][0]["url"]))           # turned + 2.5D, cut out
        steps.append({"slot": i, "edit": o.get("job_id"), "style_25d": o2.get("job_id")})
    comp = team_compose.paste(pics, job["layout"])                   # paste by the layout
    cn = f"team_{job['id']}_comp.png"
    lg = light_graph(job, cn, seed)                                  # light 2.5D, faces kept
    o = gpu_mgmt.run(st["kind"], {"workflow": lg, "images": {cn: base64.b64encode(comp).decode()}}, WAIT_S, gpu_id=st["gpu_id"])
    d = asset.root() / "teams"; d.mkdir(parents=True, exist_ok=True)   # ASSET_ROOT/teams
    p = d / f"team_{job['id']}.png"                                  # one file per job
    p.write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))              # the team picture
    maid_ids = [s["maid_id"] for s in job["slots"]]                  # who is in it
    p.with_suffix(".json").write_text(json.dumps({"image": p.name, "render_job_id": job["id"], "kind": "team",
        "maid_ids": maid_ids, "layout": job["layout"], "slots": job["slots"], "steps": steps, "seed": seed,
        "light_25d": {"gpu_job_id": o.get("job_id"), "workflow": lg}, "created_at": int(time.time() * 1000)},
        ensure_ascii=False, indent=1), encoding="utf-8")             # every id and setting, next to it (goes to S3 too)
    r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
                   json={"path": str(p), "kind": "team", "team": {"maid_ids": maid_ids, "layout": job["layout"]["code"]},
                         "model": "qwen_image_edit_2511_lightning+style_25d+team_light_25d", "seed": seed,
                         "prompt": job["trigger"], "style": "mymaid25d", "width": job["layout"]["width"],
                         "height": job["layout"]["height"], "gpu_job_id": o.get("job_id")})   # pending; API -> S3 -> DB
    r.raise_for_status()
    log.info("job %s (team): registered", job["id"])                 # ids only

# run_one 第一行之後：
    if kind == "team":                                               # 4 maids -> one picture
        return run_team(job)
```

## 8. 管理站（assets/page.tsx）
- 第 4 列「合照」：版面下拉（`GET /admin/team-layouts`）＋已勾的女僕依勾選順序列出，每位一個轉向下拉（不轉／朝左／朝右）＋「產合照」按鈕。
  勾的人數 ≠ 版面格數時按鈕灰掉。第 2 格＝中間、最前面（版面裡 z 最大）。
- 合照待審：`GET /admin/assets?kind=team&status=pending`（現有 API），每張可核准／退回（現有 `/assets/{id}/approve|reject`）。
- 4 語新字：teamTitle（合照）、teamLayout（版面）、teamTurn（轉向）、teamNone（不轉）、teamGo（產合照）、teamQueued（已排入合照）。

## 驗證（改完後我做）
1. 跑 migration 0026（你核准後由我執行並讀回限制）。
2. 透過 dev 網域的管理站：勾 027、017、029、005 → 產合照 → 等 worker（worker 要你重啟才會載新程式）。
3. 讀回：`game.asset` 有一筆 kind=team、storage=s3、s3_key=`teams/team_<id>.png`、origin.team 4 位；S3 上有 png＋json；管理站看得到並能核准。
