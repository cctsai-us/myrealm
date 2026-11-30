# 寫死的資料清單（2026-11-26，第 2 批相關的檔案）

規則：名字、價格、清單、提示詞、範例都不可寫死，要放 DB、可編輯、透過 API 寫入。
下面列出第 2 批動過的檔案裡所有寫死的資料。「我今天加的」和「原本就有的」分開列。
程式結構本身（欄位名、API 路徑、錯誤代碼）不算資料，不列。

## A. 我今天加的
| # | 位置 | 寫死的內容 |
|---|---|---|
| A1 | `backend/data/eras/honnoji_1582/era.json` `dress_code.maid_outfit` | `ankle-length kosode kimono with an obi, tabi socks and zori sandals`（我自己寫的服裝文字） |
| A2 | 同上 `dress_code.maid_negative` | `short kimono, bare legs, bare thighs, barefoot, maid uniform, apron, maid headdress`（我自己寫的） |
| A3 | `backend/controller/outfit_render.py` `LOOK_KEYS` | 哪 12 項特徵放進提示詞、順序（臉、眉、眼型、眼色、髮長、髮質、髮色、髮型、膚、痣、特徵、配件） |
| A4 | 同上 `look_words()` | 髮長＋髮質＋髮色接成一句，後面加英文字 `hair` |
| A5 | `backend/controller/figure_gen.py` `redraw()` | 退回理由文字「重畫（提示詞修正）」 |
| A6 | 同上 `_from_file()` | `level` 沒給時預設 1 |
| A7 | `backend/controller/catalog.py` `MAID_STATS` | 女僕要另外保存的欄位清單：`height_cm`、`level`、`attributes` |
| A8 | `backend/tests/test_era_maids.py` | 測試用的服裝字 `ankle-length test kosode`、`barefoot`（跟著 A1、A2） |
| A9 | dev 資料庫 | A1、A2 已經透過種子匯入 dev 的 `game.era.dress_code` |

## B. 原本就有的（在我這次動過的檔案裡）
| # | 位置 | 寫死的內容 |
|---|---|---|
| B1 | `backend/worker/render.py` `MODEL` | `qwen_image_edit_2511_lightning`、`anima_merge+mymaid25d_anima_c_e3@0.5` |
| B2 | 同上 `STYLE`、`TEMPLATE` | `outfit_edit`、`mymaid25d`、`new_maid` |
| B3 | 同上 | 圖片尺寸 `832`×`1216`（寫進資產紀錄） |
| B4 | 同上 | 換服裝固定送 `comfyui_edit` 到 `ai-02/0`；新女僕送 `comfyui_image` |
| B5 | `backend/controller/outfit_render.py` | 提示詞片段 `the outfit shown in image 2`、`her new outfit` |
| B6 | 同上 | 上限 `MAX_MAIDS = 50`、`MAX_SETS = 25`、上傳 15 MB、接受的副檔名 png／jpg／webp |
| B7 | `backend/controller/catalog.py` | `ARCH_LISTS`（典型人物的 7 個清單鍵）、`skin_bias` 是唯一的偏好、`scope` 只有 maid／rift |

## 移除方式（等 CC 同意）
- A1、A2、A9：從 era.json 刪除，再重新匯入 dev。時代服裝文字由 CC 或內容 session 提供。
- A3、A4、A5、A6：改成 DB 設定（`script/seed/settings.json` → 設定 API），程式只讀設定，沒有設定就報錯，不猜。
- A7、B7：照 era.json 的欄位自動保存，不列清單。
- A8：測試改成用測試自己寫入的設定值。
- B1–B6：原本就有，要不要一起改由 CC 決定。
