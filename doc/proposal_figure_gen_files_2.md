# 提案：第 2 批的檔案結構：產生一個時代的全部女僕（2026-11-26）

依 CC 11-26 的指示改寫，取代 proposal_figure_gen_files.md 裡「女僕三種」那一段。
CC 同意這份結構之後，再提出完整程式碼（每行附註解）。

## 一、規則（CC 11-26）
1. era.json 的 `figures {}` 一律用 **uuid 當鍵**。英文代號放在另一個欄位 `code`，只給人看，不拿來關聯。
2. 每位人物都有完整欄位，男女都一樣。會成為女僕的人物多一個 `maid {}`，裡面放女僕該有的全部特徵。
3. 產生一個時代的女僕，有兩種來源：
   - **每個史實一位**：
     1. 先從一般女僕特徵（`templates/maid/traits.json`）抽一位，人格組任選一種。
     2. 再用這個時代的女僕特徵覆蓋：服裝、髮型、髮色、膚色等。
   - **人物女僕**：`figures {}` 裡有 `maid {}` 的每一位各一位，特徵全部照她的 `maid {}`；人格也從 4 種任選一種。
4. 每一位取出全部特徵後，透過 gpu_mgmt 送 ComfyUI 產立繪。
5. 順序不變：先建 DB 列（pending）→ 產圖 → 存 ai-02 ＋ 同名 JSON → 上傳 S3 → 依序寫入 DB → json → Redis。

## 二、era.json 新增的兩段（格式由我寫進 README；內容由內容 session 填）
```json
"maid_traits": {                       // 這個時代用來覆蓋的女僕特徵；鍵和 templates/maid/traits.json 一樣
  "hair_style": [ { "id": "taregami", "zh": "垂髮", "en": "long straight hair tied low at the back", "weight": 10 } ],
  "hair_color": [ ... ], "skin": [ ... ], "eye_color": [ ... ], "accessories": [ ... ],
  "outfit":     [ { "id": "kosode_work", "zh": "工作用小袖", "en": "...", "weight": 10 } ]   // 女僕立繪的服裝
},
"figures": {
  "3282efe0-1fa6-4bab-aee2-b2cb0c0d26d2": {
    "code": "akechi_mitsuhide", "gender": "male", "age": 54,
    "name": { "zh": "...", "en": "...", "ja": "..." }, "title": { "zh": "..." },
    "historical": { ... }, "design": { ... },      // 全部欄位，男女一樣
    "maid": { "height": "...", "skin": "...", ..., "outfit": "..." }   // 只有會成為女僕的人物才有；值是選項代號
  }
}
```
- `maid {}` 和 `maid_traits` 的值是選項代號，先查這個時代的選項，再查預設範本。對不上就整批匯入失敗。
- site.json 的 `maids.star5` 目前寫 `akechi_mitsuhide`，要改成 uuid（內容 session 改）。

## 三、檔案
```
backend/
├─ data/eras/README.md                 改：寫明 figures（uuid 鍵、code、全部欄位、maid）和 maid_traits 的格式
├─ migrations/versions/0017_era_maids.py   新：
│     game.figure 加 era_id、code、gender、data、maid（jsonb）
│     game.maid 加 era_reg（boolean）、event_id（每個史實一位，唯一）、figure_id（每位人物一位，唯一）；
│       era_id 已有（0016）。三種女僕（CC 11-26）：
│         一般女僕：era_id 空、era_reg false
│         時代一般女僕（每個史實一位，不是來自人物）：era_id 有、era_reg true、event_id 有
│         人物女僕：era_id 有、era_reg false、figure_id 有
│       所有女僕都有人格：archetype、personas_version、personality 改回必填
│       拿掉 kind、famous_code 和它們的檢查（由上面三個欄位表示）
├─ model/era.py                        改：Figure 加上面的欄位
├─ model/maid.py                       改：Maid 加 event_id、figure_id；拿掉 famous_code
├─ helper/maid_files.py                改：COLUMNS 跟著改
├─ helper/figure_cache.py              新：Redis 快取 maid:<uuid>，內容和 maid.json 一樣；只由 API 寫入、讀取
├─ controller/catalog.py               改：匯入 figures（用檔案裡的 uuid 當 id，upsert）和 maid_traits（特徵選項，scope maid＋era_id）
├─ controller/figure_gen.py            新：產生一個時代的女僕
│     每個史實：roll_set 抽一組、任選一位人格 → 用時代特徵覆蓋 → 建列（era_id、era_reg true、event_id、pending）
│     每位人物：照 maid {} 建列（era_id、era_reg false、figure_id、pending）；人格也從 4 種任選一種（CC 11-26）
│     已經有女僕的史實、人物就跳過（重跑不會多產）；每位建一筆 render_job，放進佇列
├─ controller/render_job.py            新：建工作、工作完成（登記資產 → 女僕改 generated → maid.json → Redis）、
│                                       失敗、審核（核准／退回 → 女僕狀態 → maid.json → Redis）、列表
├─ controller/maid.py                  改：玩家的候選女僕只從「沒有時代、已核准」的女僕裡挑（CC 決定要不要）
├─ router/figure.py                    改：加下面的 API
├─ worker/render.py                    改：新女僕和人物女僕改走 render_job（換服裝照舊，第 5 批再改）
└─ tests/test_figure_gen.py            改：加測試（見五）
script/seed_modules.py                 不變：已經會送全部 era.json 給匯入 API
script/e2e/era_maids.py                新：從 dev 網域在後台按「產生」→ 看圖 → 核准，逐筆讀回
web/apps/admin/src/app/[locale]/
├─ sites/page.tsx                      改：每個時代一顆「產生這個時代的女僕」按鈕，顯示會產幾位、已有幾位
└─ maids/page.tsx                      改：列出種類、時代、史實或人物、狀態、立繪；核准／退回
```

## 四、API（全部要後台登入）
| 方法 | 路徑 | 做什麼 |
|---|---|---|
| POST | `/admin/eras/{code}/maids/generate` | 這個時代還沒有女僕的史實、人物各產一位 → 回傳新建的女僕 uuid 和工作 uuid |
| GET | `/admin/eras/{code}/maids` | 這個時代的女僕：每位的來源（史實／人物）、狀態、立繪網址 |
| GET | `/admin/render/jobs` | 工作列表與狀態 |
| POST | `/admin/render/jobs/{id}/done` | worker 回報完成：登記資產 → 女僕 generated → maid.json → Redis |
| POST | `/admin/render/jobs/{id}/fail` | worker 回報失敗（只記錯誤種類） |
| POST | `/admin/render/jobs/{id}/review` | {approve, note?} → 資產和女僕改 approved／rejected → maid.json → Redis |

## 五、驗證
1. 拋棄式 DB、假的 gpu_mgmt，用測試自己建的時代、史實、人物：
   - 每個史實一位、每位人物一位；重跑不會多產。
   - 覆蓋後的特徵確實來自時代選項；人物女僕的特徵和 `maid {}` 一致。
   - DB、同名 JSON、maid.json、Redis 逐欄核對；核准、退回都核對。
   - 玩家的候選女僕不會拿到時代女僕或還沒核准的女僕。
2. dev：
   - 等內容 session 填好本能寺之變的 `figures`、`maid_traits` 之後，從 dev 網域按「產生」。
   - 圖傳到您的 Mac，逐筆從 DB、json、Redis 讀回核對。

## 六、要先有的東西
- era.json 的 `figures`、`maid_traits` 內容。現在本能寺之變還沒有，dev 的人物表是 0 筆。
- 沒有這些內容之前，程式和測試都可以先做；dev 實際產圖要等內容填好。
