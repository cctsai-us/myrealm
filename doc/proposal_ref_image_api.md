# 提案（第 2 版）：出圖 API 支援參考圖（嚴格／寬鬆）（myrealm_05，2026-11-29，等老闆 OK）
老闆 11-29：「the api must support using images as a reference (both strict and loose)」「i thought the old new_maid supported images」
第 1 版要新增 asset 類別＋migration，是我沒先查現有程式；作廢。

## 現有的（沿用，不改）
- `POST /api/v1/admin/uploads`（`backend/router/maid.py:108`）：上傳制服照片 → 存 ASSET_ROOT/uploads/ → 回 `ref_path`。
  管理網站 `web/apps/admin/src/app/[locale]/assets/page.tsx` 已經在用。
- `POST /api/v1/admin/maids/render`（`backend/router/maid.py:117`）帶 `ref_path`：
  `backend/worker/render.py:40` outfit_graph → Qwen-Edit-2511，image 1＝女僕圖、image 2＝制服照片，
  提示詞＝設定 `outfit_render_prompt`；之後 2.5D pass。這就是 **strict**（照圖穿）。
- 只有「換衣服」支援；新女僕的第一張圖（new_maid txt2img）不收圖。

## 要加的
1. **loose**：同一條 Qwen-Edit 流程，提示詞換成新設定 `outfit_render_prompt_loose`（照圖的類型、配色、風格，細節可不同）。
   `RenderIn` 加 `ref_mode: "strict" | "loose" = "strict"`；controller 依 mode 選設定。
2. 新的 era／不屬於 era 女僕出圖 API（proposal_char_render_api.md）也收 `ref_path`＋`ref_mode`，走同一條：
   先 txt2img 出她本人 → Qwen-Edit 照制服照片換衣 → 2.5D → media.uniform。
3. `backend/data/global/maids.json` 的 uniform 存 `ref_path`（上傳回的路徑），範本 uniform 改成
   `{"ref_path": "str", "inner": "str"}`（拿掉我先前放的 asset_id、url）。

## 檔案
| # | 檔案 | 新／改 |
|---|---|---|
| 1 | `/home/cctsai/dev/myrealm/backend/router/maid.py` | 改：RenderIn 加 ref_mode |
| 2 | `/home/cctsai/dev/myrealm/backend/controller/outfit_render.py` | 改：enqueue 依 ref_mode 選提示詞設定 |
| 3 | `/home/cctsai/dev/myrealm/backend/controller/char_render.py` | 新（proposal_char_render_api.md）：同樣收 ref_path、ref_mode |
| 4 | `/home/cctsai/dev/myrealm/backend/data/templates/global/maids.json` | 改：uniform → ref_path、inner |
| 5 | 管理網站設定 `outfit_render_prompt_loose` | 新增設定 |
不用 migration、不用新 asset 類別、worker 不用改。

## 程式全文（第 1、2 項，等老闆 OK）
### `/home/cctsai/dev/myrealm/backend/router/maid.py` 第 90–94 行 RenderIn、第 117–119 行
```diff
 class RenderIn(BaseModel):                                           # POST /admin/maids/render
     player_id: uuid.UUID | None = None                               # the maids' player; None: the super player
     maid_ids: list[uuid.UUID]                                        # the ticked rows
     outfit_text: str = Field("", max_length=1000)                    # "new outfit" input
     ref_path: str | None = None                                      # from POST /admin/uploads, if a photo was given
+    ref_mode: Literal["strict", "loose"] = "strict"                  # strict: wear the photo as is; loose: its style only
 ...
 def render(body: RenderIn, db: Session = Depends(get_db)) -> dict:
-    return outfit_render.enqueue(db, body.maid_ids, body.outfit_text, body.ref_path, body.player_id)   # {queued, skipped}
+    return outfit_render.enqueue(db, body.maid_ids, body.outfit_text, body.ref_path, body.player_id, body.ref_mode)   # {queued, skipped}
```
（檔頭 `from typing import Literal`，若還沒有就加。）
### `/home/cctsai/dev/myrealm/backend/controller/outfit_render.py` 第 52 行、第 66 行
```diff
-def enqueue(db, maid_ids: list[uuid.UUID], outfit_text: str, ref_path: str | None, player_id: uuid.UUID | None = None) -> dict:   # new outfit, one job per maid
+def enqueue(db, maid_ids: list[uuid.UUID], outfit_text: str, ref_path: str | None, player_id: uuid.UUID | None = None,
+            ref_mode: str = "strict") -> dict:                      # new outfit, one job per maid; ref_mode: strict / loose
 ...
-    template = setting.get(db, "outfit_render_prompt")               # e.g. "Dress the woman in image 1 in {outfit}. ..."
+    key = "outfit_render_prompt_loose" if ref_path and ref_mode == "loose" else "outfit_render_prompt"   # loose only with a photo
+    template = setting.get(db, key)                                  # strict: "Dress the woman in image 1 in {outfit}. ..."
```
### 管理網站設定 `outfit_render_prompt_loose`（新增；初稿，你改）
```
Dress the woman in image 1 in {outfit}: an outfit inspired by image 2 — same kind of garment, colors and style, but the details may differ. Keep her face, hair, body and pose unchanged.
```
