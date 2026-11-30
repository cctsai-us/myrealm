# 提案：素材頁第 3 個分頁「服裝」（Outfits）

2026-11-29 myrealm_07。老闆：「add a tab after custom, as the 3rd tab — for 1) uniforms and 2) battle suits」。

## 用現有的服裝表，不另開表
- 現有 `game.outfit`：code、name、description、archetype、reference_path、active、sort。
- 現有 API：`GET /admin/outfits`、`PUT /admin/outfits/{code}`（router/maid.py:154-161）。目前表是空的。
- 上傳參考照片沿用 `POST /admin/uploads`。

## 要補的兩個欄位（migration 0031）
| 欄位 | 型別 | 用途 |
|---|---|---|
| `kind` | text，只能是 uniform、battle_suit、casual | 分成制服或戰鬥服；之後換服裝產出的圖，會依這個欄位自動標上衣服類別 |
| `names` | jsonb，{en, ja, zh_tw, zh_cn} | 名稱 4 種語言（規定）；原本的 `name` 保留 |
- `description` 拿來放出圖用的服裝文字（英文）。`reference_path` 放上傳的參考照片。

## 第 3 個分頁（assets/page.tsx，`?tab=outfits`）
- 分頁名稱（老闆：call it outfits）：zh-TW「服裝」、zh-CN「服装」、en「Outfits」、ja「衣装」。
- 分成兩區：**1) 制服**、**2) 戰鬥服**。每區一張表，欄位是代碼、名稱（4 語）、服裝文字、參考照片縮圖、啟用、排序，每列都有「編輯」。
- 每區下面一個「新增」表單：代碼、4 語名稱、服裝文字、上傳參考照片 → `PUT /admin/outfits/{code}`，把 kind 一起送出。
- 現有 `global/maids.json` 的那套制服（只有照片）：由我透過 API 建成第一筆制服，名稱和文字留空，等你填。

## 接下來（這次先不做，等這頁好了再提）
- 換服裝時改成選「這一套」，worker 照它的文字和照片出圖，產出的主圖自動標上 kind。
- 姿勢組依衣服類別挑來源：站姿用便服或制服，備戰用制服或戰鬥服。

## 檔案
```
backend/migrations/versions/0031_outfit_kind_names.py   新  加 kind、names
backend/model/maid.py                                   改  Outfit 加兩個欄位
backend/controller/maid.py                              改  OUTFIT_FIELDS、outfit_view 加 kind、names；檢查 kind
backend/router/maid.py                                  改  OutfitIn 加 kind、names
web/apps/admin/src/app/[locale]/assets/page.tsx         改  第 3 個分頁（素材頁是 05 的，改之前先通知）
web/apps/admin/src/i18n/locales/*.json                  改  新字（4 語）
```

## 驗證
在 dev 網域的管理站新增 1 套制服、1 套戰鬥服，含上傳照片，用 API 讀回 DB，再編輯一次讀回。測試資料用自己建的 code，測完由你決定要不要保留。
