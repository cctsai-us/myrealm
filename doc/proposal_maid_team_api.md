# 提案：管理站任選 4 位女僕 → 一個 API 產出合照

2026-11-29 myrealm_07。測試已通過的流程（第 7 版，`~/Downloads/team4_front_r7_25d_d0.3.png`）改成產品的 API。
腳本 `script/maid_team_compose.py` 已存檔（測試工具，保留）。

## 流程（和測試一樣）
1. 管理站勾 4 位女僕 → 選版面 → 每位選「不轉／朝左／朝右」→ 按「產合照」
2. API 排一個 job（kind = `team`）進現有佇列 `render:outfit`，worker 依序做：
   ① 要轉身的那幾位：Qwen-Edit 2511（comfyui_edit，ai-02/0）文字轉身 → 2.5D（現有 style_graph，0.55）
   ② 照版面貼圖（PIL，不經 AI，臉不變）
   ③ 整張輕 2.5D（Anima＋LoRA，版面裡的 denoise，head_keep 保護 4 張臉）
   ④ 存檔、登記成待審核的 asset → 管理站「素材」頁核准

## 檔案樹
```
backend/data/global/team_layouts.json   （新）版面＋轉身文字＋輕 2.5D 強度（路徑請老闆定）
backend/helper/team_compose.py          （新）貼圖函式：腳本和 worker 共用同一份
backend/router/maid.py                  （改）+ POST /admin/maids/team
backend/controller/outfit_render.py     （改）+ team()：找 4 位的核准圖 → 排 job
backend/worker/render.py                （改）+ kind "team"
script/maid_team_compose.py             （改）改 import helper/team_compose.py（不重複程式）
web/apps/admin/src/app/[locale]/...     （改）女僕清單勾 4 位 + 「產合照」按鈕（哪一頁請老闆定）
```

## 資料：backend/data/global/team_layouts.json
```json
{"team_layouts": [{"code": "team4_front", "name": {"en": "Team of 4", "ja": "4人チーム", "zh_tw": "四人隊伍", "zh_cn": "四人队伍"},
  "width": 864, "height": 1536, "background": "#FFFFFF", "denoise": 0.3,
  "slots": [{"x": 0.15, "y": 0.72,  "h": 0.90, "crop": 1.0, "z": 2},
            {"x": 0.45, "y": 0.855, "h": 1.35, "crop": 1.0, "z": 4},
            {"x": 0.74, "y": 0.705, "h": 0.85, "crop": 1.0, "z": 3},
            {"x": 0.90, "y": 0.68,  "h": 0.78, "crop": 1.0, "z": 1}]}],
 "team_turns": {"left":  "Turn this same girl's body and face slightly, about 20 degrees, to her left. Keep ...",
                "right": "Turn this same girl slightly, about 20 degrees, so that her body and face point toward the left edge of the picture. Keep ..."}}
```
數字＝第 7 版測試值；轉身文字＝現在 `facedetailer_ipadapters.json` → `rift_3d.maid_team_turn_try` 裡的 TEST ONLY 句子（搬過來後刪掉舊的）。
注意：「朝右」那句實際上要寫「朝畫面左邊」，寫「她的右邊」時 Qwen 3 次都轉錯。

## 程式（重點）
```python
# backend/router/maid.py
class TeamIn(BaseModel):                                             # POST /admin/maids/team
    maid_ids: list[uuid.UUID] = Field(..., min_length=4, max_length=4)   # slot order = layout order (center = slot 2)
    layout: str = Field(..., max_length=40)                          # team_layouts.json code
    turns: list[Literal["none", "left", "right"]] = Field(..., min_length=4, max_length=4)   # per slot

@admin_router.post("/maids/team")                                    # one team picture of 4 approved maids
def team(body: TeamIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.team(db, body.maid_ids, body.layout, body.turns)   # {queued: job id}

# backend/controller/outfit_render.py
def team(db, maid_ids, layout: str, turns: list[str]) -> dict:       # 4 maids -> one queued job
    lay = next((l for l in _g("team_layouts")["team_layouts"] if l["code"] == layout), None)   # the layout
    if lay is None:
        raise AppError(404, "team.layout", "找不到這個版面")
    srcs = [asset.approved_full_body(db, m) for m in maid_ids]       # each maid's approved picture (via AssetRepo)
    if None in srcs:
        raise AppError(409, "team.no_picture", "有女僕還沒有核准的全身圖")
    jid = uuid.uuid4().hex                                           # the job id
    _push({"id": jid, "kind": "team", "maid_ids": [str(m) for m in maid_ids], "srcs": srcs, "layout": lay, "turns": turns})
    return {"queued": jid}

# backend/worker/render.py  (run_one, kind == "team")
pics = []
for src, turn in zip(job["srcs"], job["turns"]):                     # one per slot
    if turn == "none":
        pics.append(Path(src).read_bytes()); continue                # her approved picture as is
    e = edit_text(src, TURNS[turn])                                  # Qwen-Edit, comfyui_edit ai-02/0
    pics.append(style_pass(e))                                       # 2.5D, the same style_graph as outfits
comp = team_compose.paste(pics, job["layout"])                       # helper: paste by the layout (no AI)
out = light_25d(comp, job["layout"]["denoise"])                      # Anima + LoRA img2img, head_keep on every face
save + register                                                      # see question 2
```

## 要老闆決定
1. `team_layouts.json` 的路徑與名稱（我建議 `backend/data/global/`，和其他跨 era 資料放一起）。
2. **合照的 asset 歸屬**：asset 表一筆只能掛一位女僕（`maid_id`）。選項：
   a) 新增 kind `team`，`maid_id` 留空，另加欄位存 4 位的 id（要 migration）
   b) 只存檔（`ASSET_ROOT/teams/<job id>.png`）＋記錄 json，不進 asset 表（管理站另開一頁看）
3. 管理站放哪一頁：「女僕清單」勾 4 位，或另開「合照」頁。
4. 05 正在改同一個 worker 和佇列（era 出圖 API）；兩邊都要改 `worker/render.py`，誰先改、誰合併。
