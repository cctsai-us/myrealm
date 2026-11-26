# 後台「女僕素材」頁 v2（提案，待核准）

## 畫面

```
女僕素材
[ 全部 (Z) ] [ 已核准 (X) ] [ 已退回 (Y) ]                       ← 第一列：狀態篩選，預設「全部」
┌ 新增 ────────────────────────────────────────────────────┐
│ 新服裝 [ 文字輸入：服裝描述 ]  新制服 [ 上傳制服照片 ]  [ OK ] │ ← 第二列：產新圖
└──────────────────────────────────────────────────────────┘
 #  | [☐全選] | 大頭照 | 登錄編號 | 原型 | 預設名 | 狀態 | 時間 | 動作
 1  | [☐]     |  (●)   | No.649373 | cand1 | —     | 已核准 | …    | [退回]
 2  | [☐]     |  (●)   | …         | …     | …     | 已退回 | …    | [核准]
```
- 左邊兩欄：序號、勾選框；標題列的勾選框＝全選／全不選（只選目前篩選出來的列）。
- 狀態變更與產新服裝都只作用在勾選的列：動作欄的按鈕套用到所有勾選、且狀態相符的列
  （按「退回」→ 勾選中已核准的都退回）；沒有勾選時按鈕不能按。

已決定（2026-11-24）：已核准↔已退回可以互相切換。新 migration 改寫 `game.asset_guard`：
兩者之間可切換狀態與審核欄位；圖片內容欄位（path、sha256、model…）仍不可改。

- 點大頭照：跳出視窗，上方是大圖輪播，下方是這位女僕所有圖片的縮圖，點縮圖就跳到那一張。
- 輪播用 0050tech 已在用的 `embla-carousel-react@8.6.0`（`~/dev/0050tech/web/apps/site/src/components/Home.tsx` 的 `NewsCarousel` 寫法），不自己寫。
- 各狀態的數字：一次讀 `GET /admin/assets?limit=1000`，在前端計數與篩選（目前每次只讀一種狀態）。

## 要改／新增的檔案

```
web/apps/admin/
├── package.json                                   [修改] 加 embla-carousel-react 8.6.0
├── src/app/[locale]/assets/page.tsx               [修改] 篩選列、新增列、表格、動作欄
├── src/components/MaidGallery.tsx                 [新增] 輪播＋縮圖視窗（Embla 主圖 + 縮圖列）
└── src/i18n/locales/{zh-TW,zh-CN,en,ja}.json      [修改] 新字串
backend/
├── router/asset.py, controller/asset.py           [修改] 見下方待決定 1
├── router/maid.py, controller/maid.py             [修改] POST /admin/maids/{maid_id}/render：送 gpu_mgmt 產新圖
├── router/maid.py (outfits)                       [修改] POST /admin/outfits/{code}/reference：上傳制服照片
└── worker/render.py                               [新增] 等 gpu_mgmt 完成 → 存 ASSET_ROOT → 登記為 pending
```

已決定（2026-11-24）：產新服裝一律用 Qwen-Image-Edit-2511（lightning 4 步）換裝：image1＝她已核准的全身照，
文字描述＝換裝指令，上傳的制服照片＝image2 參考圖（有才接）；只換服裝，臉、髮、身形、姿勢、背景不變。
經 gpu_mgmt；產出存 ASSET_ROOT/maids/<maid_id>/，登記為 pending（kind full_body，outfit 描述記在 prompt）。

## 待決定（已全部回答，保留紀錄）

1. 「已核准」的圖要能「退回」：資料庫觸發器 `game.asset_guard`（migration 0006）規定已核准的列永遠不能改、不能刪。
   要做這顆按鈕，必須改這條規則。
2. 「OK 產新圖」是對哪幾位女僕產：表格勾選的那幾位？還是全部已核准的？
3. 新服裝（文字）和新制服（照片）同時有填時，用哪一個；產圖用哪個模型（LoRA 文字產圖，或 Qwen-Image-Edit 換裝）。
