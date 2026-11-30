# 提案：照服裝選合照（不是照女僕）

2026-11-29 myrealm_07。老闆：「i want to be able to pick any outfit to gen a team shot. that's not by maid, it's by outfit」。

## 要先補的：每張圖記下「穿的是哪一套」
- 現在素材表只記衣服類別 `outfit_kind`（制服、便服、戰鬥服），沒有記是哪一套，例如 tactical_1。
- 原本的 `outfit_id` 欄位不能用：資料庫規則規定，女僕全身圖（kind full_body）的 outfit_id 必須是空的（ck_asset_owner）。
- 所以新增一個欄位 `outfit_code`（migration 0033）。它不在保護觸發器鎖住的欄位裡，核准後也能補。
  - 換服裝時選了某一套 → worker 登錄時寫上那套的 code。
  - 姿勢圖 → 沿用來源圖的 outfit_code，跟 outfit_kind 的做法一樣。
  - 新女僕第一張 → 便服，沒有特定一套，記成 `casual`。
  - 舊圖：只能從紀錄檔裡找（19:20 之後產的才有），其他留空。

## 流程
1. **選一套服裝**（下拉，列出所有啟用中的服裝，加上「便服」）。
2. **系統列出「有這套服裝核准姿勢圖」的女僕**，顯示每位有哪幾個角度。
3. **勾 4 位** → 產合照。每一格挑「這位女僕、這套服裝、這格角度」最新一張已核准的姿勢圖。缺圖就回報缺哪一張，不會自己生。
4. **缺圖的女僕**：同一個畫面上有「幫她產這套服裝的姿勢組」按鈕。依序是：先換服裝（如果她還沒有這套的核准主圖）→ 核准 → 產姿勢組 → 核准。

## 檔案
```
backend/migrations/versions/0033_asset_outfit_code.py  新  asset 加 outfit_code
backend/model/asset.py、controller/asset.py、router/asset.py  改  欄位、FIELDS、AssetIn
backend/worker/render.py                                改  登錄時帶 outfit_code（換服裝、姿勢圖）
backend/controller/outfit_render.py                     改  team(outfit_code)：只挑這套服裝的姿勢圖；poses(outfit_code)：來源用這套服裝的主圖
backend/router/maid.py                                  改  TeamIn、PosesIn 加 outfit_code；新增 GET /admin/outfits/{code}/maids（誰有這套服裝的哪些姿勢圖）
web/apps/admin/src/app/[locale]/assets/page.tsx         改  自訂素材分頁的合照列：先選服裝，再從「有這套的女僕」裡勾 4 位
```
素材頁是 05 的檔案，改之前先通知它。
