# myrealm_rule 交接（2026-12-04）

寫給接手經濟規則、SIM、玩家等級的人。內容都是 12-04 結束時實際查到的狀態。

## 1. 老闆 12-04 定的規則（必須遵守）

- **測試資料**：每次測試（SIM）都建新的測試員。玩過的紀錄和女僕資料都掛在這位測試員名下，不沿用舊玩家。
- **正式程式不能有測試員專用的程式碼**：測試員要跟一般玩家走完全一樣的路，不能在 `dependency/line.py` 的測試員分支或任何地方另外加邏輯。
- **起始女僕**：玩家第一次進遊戲就要拿到起始女僕，不管有沒有讀信。
  1. 隨機挑一個可用的時代。
  2. 從該時代的非時代女僕（`era.json` 的 `universe.starter.list`）隨機抽 N 位。
  - N 來自設定 API 的 `starting_maids`，不能寫死。
- **圖組**：取消圖組概念。三種角色（起始女僕、一般女僕、裂隙）各一個池子，一律用第 1 組；資料表結構不改。名字可以重複，用 12 字母 id 區分。
- **欠薪**：要把離開的女僕請回來，玩家必須先付清欠她的薪水。老闆選了做法 A（「我的女僕」頁列出已離開的女僕，加「付清欠薪並請回」按鈕），之後說先暫停（ON HOLD），程式還沒寫。
- **費用頁**：老闆不滿意現在的費用頁，要重新提案欄位和算法。提案在 12-04 對話裡，老闆還沒回覆。
- 這些規則之外，CLAUDE.md 和 memory 的所有規則照舊。特別注意：
  - 先提結構，OK 後再貼完整程式（每行註解），OK 後才動手；
  - 回覆不超過 40 行；
  - 不可以用猜的，要先讀程式。

## 2. 現在的狀態

### 2.1 P0：模擬玩家沒有女僕（還沒修）
- 現象：SIM 裡模擬玩家 5dce7a 一位女僕都沒有，攻擊、突襲之後畫面卡住，6 分鐘內出現 10 筆錯誤。
- 原因（已讀程式、查過 dev 資料）：
  1. 起始女僕只在兩處發：打開信件第一次進某時代時（`backend/controller/letter.py:27` → `k()` → `maid_life.starting()`），以及從事件出擊時（`backend/controller/sortie.py:13`）。進遊戲時不會發。
  2. `starting()`（`backend/controller/maid_life.py:37-57`）只發「在玩家圖組有核准圖」的女僕。5dce7a 當時抽到圖組 2，本能寺 20 位起始女僕在圖組 2 都沒有核准圖，所以發了 0 位，而且沒有報錯。
  3. 每個時代只發一次，之後也不會補發。
- 已做：圖組固定為 1（見 2.2）。
- 沒做：「第一次進遊戲就發」的程式。我提過兩個版本，都被老闆否決：
  - 加在 `dependency/line.py`：測試員分支也加了程式，違反「正式程式不能有測試員程式碼」；
  - 改由第一個畫面 `GET /slot` 觸發：還沒確認。
- 接手的人要重新提案，並且先讀程式，確認玩家進遊戲時第一個呼叫的 API 是哪一個。
- 我寫過、但沒套用的函式（可以參考，也可以不用）：`first_entry(db, p)`
  - 有 `maid_hired` 紀錄就跳過；
  - N 讀 `starting_maids`，沒設就回 409；
  - 可用的時代：有已發布事件，且至少 N 位非時代女僕有 `s1_era_front` 核准圖；
  - 隨機挑一個可用的時代後，呼叫 `starting()`；
  - 沒有可用的時代就回 409，不悄悄發 0 位。

### 2.2 圖組固定第 1 組（已完成，dev）
- 設定 `era_image_sets` 已改成 `{"default": 1}`，讀回確認。
- `backend/controller/letter.py` 的 `k()`：不再隨機抽組，一律 `r.add(p.id, code, 1)`。
- `backend/migrations/versions/0061_set_one.py`：只改資料，`UPDATE game.player_era SET k = 1 WHERE k <> 1`。已在 dev 跑完，6 位玩家全部是第 1 組。
  - 0060 被別的 session 用了（`0060_team_character_ids.py`）。
- 刪除第 2 到第 5 組（三種角色）：
  - 新 API：`DELETE /admin/assets/sets?keep=1`；
  - 程式：`backend/controller/asset.py` 的 `delete_sets()`、`backend/model/asset.py` 的 `of_other_sets()`、`backend/model/image_check.py` 的 `drop_for()`、`backend/router/asset.py`；
  - dev 已執行：圖片 251 筆、審圖紀錄 251 筆、ai-02 上的檔案 502 個、S3 物件 570 個。讀回剩 0 筆，第 1 組 1,033 張核准圖都還在。
- 後台角色頁拿掉「加一組」按鈕：`web/apps/admin/src/app/[locale]/eras/[code]/characters/page.tsx`。
- 測試：`backend/tests/test_asset.py::test_other_sets_selected` 通過。
  - 同檔的 `test_register_review_serve` 失敗，原因是測試資料庫沒有 `image_sizes` 設定，原本就壞。
- `doc/admin_managed.md:66` 已更新。
- 已通知 myrealm_art（它沒有第 2 到第 5 組的工作，之後只排第 1 組）和 myrealm_game（它沒有在改 `letter.py`）。

### 2.3 遊戲 › SIM 頁（已完成，dev）
- 遊戲畫面已移到「遊戲」選單下。「遊戲」選單現在依序是：遊戲畫面、SIM、規則、商城（`web/apps/admin/src/lib/menu.ts`）。
- 報告清單：`web/apps/admin/src/app/[locale]/game/sim/page.tsx`，網址 https://mymaid-admin-dev1.yoii.ai/zh-TW/game/sim
- 單份報告：`web/apps/admin/src/app/[locale]/game/sim/[run]/page.tsx`
  - 內容：問題清單、截圖（點開放大）、每個問題的留言和 OK、玩家表、步驟、刪除、「← 報告清單」。
  - SIM 類型的報告可以填「分鐘數」：`PUT /admin/e2e/runs/{run}/minutes`，存回該次的 `report.json`。
- `web/apps/admin/src/components/E2eReports.tsx`：只剩兩頁共用的型別和小函式。
- 對戰頁的「測試」分頁拿掉了「測試報告」按鈕（`web/apps/admin/src/app/[locale]/battle/page.tsx`）。
- i18n 四語新增：`menu.sim`、`menu_desc.sim`、`battle.rep_back`、`battle.rep_minutes`。
- 測試：
  - `backend/tests/test_e2e_report.py` 2 個通過；
  - 瀏覽器測試 `script/e2e/rule_pages.py` 56/56 通過，所有寫入都被攔下。
- 錯誤：`20261203-110646-sim` 被我誤填了 6 分鐘。老闆說「put 6. run it」，意思是跑一次 6 分鐘的 SIM，不是填分鐘數。那份報告的真實分鐘數不知道。

### 2.4 SIM 程式（`script/e2e/sim.py`）
- 修了一個 bug：第 83、84 行原本用 `players` 當變數名稱，跟同名函式衝突，程式一開始就當掉。改成 `played`。
- `players()` 改成每次測試都透過後台 API 建 N 位新玩家（測試員、模擬玩家），不再讀寫 `sim_players.json`。每次建的 id 寫進 `<run>/players.json`。
- 12-04 跑過的 SIM：
  - `20261204-141830-sim`：舊的 2 位模擬玩家，6 分鐘，10 筆錯誤，全部是 P0。
  - `20261204-144350-sim`：圖組改成 1 之後重跑，5dce7a 還是 0 位女僕，10 筆錯誤。
  - `20261204-151512-sim`：第一次用新建的 2 位模擬玩家（…35b0ba、…319179），被老闆喊停，沒有報告。
- 報告的錯誤分類規則 `script/e2e/issues.json:19` 的 `stamina_no_recovery`：只要是攻擊或突襲卡住，就說成「體力沒設定」，沒有查證，這次判斷錯了。要改成不猜原因。
- SIM 現在用真實時間跑，沒有快轉。我提過 `sim_settings.time_x` 快轉（做法 A），老闆同意了方向，但程式沒寫。
- 我提過從頁面按「開始」跑 SIM（工作表 + worker），老闆後來說不用，沒做。

### 2.5 dev 上留下的測試資料
- 舊的模擬玩家 sim_ZSGOYOYUXtxa（…427f87）、sim_YprrAGsTuaUt（…5dce7a），12-03 建立。
  - 留下的資料：`point_txn` 301 筆、帳本 `entry` 301 筆、`player_log` 148 筆、`battle` 2 筆、`player_maid` 5 筆、`player_era` 2 筆。
  - 0061 把 5dce7a 的圖組從 2 改成 1。
- 12-04 15:15 新建的 2 位：id 在 `/media/cctsai/ai-data-02/cctsai/myrealm/e2e/20261204-151512-sim/players.json`。
- 老闆沒有說這些要刪。帳本只能新增、不能刪除，所以要處理的話得另外提案。

### 2.6 玩家等級（已完成）
- `backend/model/player_level.py:36-39`：
  - 雇用次數改為數 `player_log` 的 `maid_hired`；
  - 欠薪離開次數改為數原因是 `unpaid` 的 `maid_left`；
  - 邀請次數照舊數 `game.maid_offer`。
- 這是配合 0055 女僕主鍵改成 (player_id, maid_id)。dev 核對：4 位玩家的雇用次數都是 5，跟有雇用時間的分身數一致。
- `maid_left` 紀錄由 myrealm_game 在 `maid_life.daily()` 寫入（老闆 12-04 核准）。

## 3. 還沒做、等老闆的事
1. P0：第一次進遊戲就發起始女僕（見 2.1）。最優先。
2. 費用頁重新設計：提案已送出，等老闆回覆。
3. 請回離開的女僕：先付清欠薪，老闆選了做法 A，目前暫停。
4. SIM 快轉 `time_x`。
5. `issues.json` 不再猜原因。
6. 對戰頁整理（規則／試打／對戰紀錄，好友和測試搬走）：提案已送出，老闆沒有回覆。
7. 第 B 部分：遊戲內商品和訂單，還沒開始。

## 4. 我犯的錯（不要再犯）
- 在 dev 資料庫上跑 SIM，又沿用舊的模擬玩家，留下測試資料。
- 把 SIM 報告原樣交出，沒有先查模擬玩家有沒有女僕；報告說原因是「體力沒設定」，我也沒有查證。
- 「put 6. run it」理解錯，去改了舊報告的分鐘數。
- 停下來等，沒有接著跑；又在沒讀程式時用猜的（「可能還沒讀信」）。
- 提案時把測試員專用的程式加進正式程式（`dependency/line.py`）。
- 一開始把報告功能埋在長提案裡，沒有先說清楚已有的程式（`browser.py` 的 `report()`、`E2eReports`）。

## 5. 未 commit 的檔案（只列我改的）
- `backend/controller/asset.py`、`backend/model/asset.py`、`backend/model/image_check.py`、`backend/router/asset.py`
- `backend/controller/e2e_report.py`、`backend/router/e2e_report.py`、`backend/tests/test_e2e_report.py`
- `backend/controller/letter.py`、`backend/migrations/versions/0061_set_one.py`、`backend/tests/test_asset.py`
- `script/e2e/sim.py`、`script/e2e/rule_pages.py`
- `web/apps/admin/src/app/[locale]/game/sim/`（新）、`web/apps/admin/src/components/E2eReports.tsx`、`web/apps/admin/src/app/[locale]/battle/page.tsx`
- `web/apps/admin/src/app/[locale]/eras/[code]/characters/page.tsx`、`web/apps/admin/src/lib/menu.ts`
- `web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,ja,en}.json`（只有上面列的 key）
- `doc/admin_managed.md`
- 其他未 commit 的檔案（district、metro-view、sanguo era.json、game/ 等）是其他 session 的，不是我改的。
