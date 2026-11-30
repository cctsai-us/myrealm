# 交接：myrealm_04 的網站／後端工作 → 新 session（2026-11-28）

老闆指示：「HAND OFF YOUR WEBSITE WORK TO A NEW SESSION」。myrealm_04 之後只做 Rift 面具（接 myrealm_03）。
**全部都沒 commit**（老闆說 commit 才 commit）。規則以 `CLAUDE.md` 為準；老闆原話記在 `doc/era_model_owner.md`（第 1–34 段）。

## 一、必讀
1. `CLAUDE.md`、`doc/admin_site_brief.md`、`doc/admin_managed.md`
2. `doc/era_model_owner.md`：時代、女僕、Rift、人物的規則，第 27–34 段是 11-27 晚到 11-28 的新規則：
   - 人物女僕：人物的 look 優先；服裝照女僕抽法（27）
   - 產生順序：先 sites、events，再一般女僕、人物女僕、Rift、人物（29）
   - 人物與人物女僕所有玩家一樣；一般女僕與 Rift 要有變化（30）
   - 女僕名字由遊戲決定，玩家不能改（32）；沒有「多位玩家共用同一位女僕」
   - 事先產好、玩家進時代時挑 50 位一般女僕、50 位 Rift、人物放進他的 era JSON；每筆都必須完全符合 schema（33）
   - Rift 的 level 指派時才知道；事先產好 5 種面具的圖（33 補充）
   - 先做女僕和人物，Rift 之後（34）
3. 老闆的工作方式（這次一再被罵的重點）：
   - 一次只做一件、先提案（真正的程式碼、每行註解）→ 老闆說 OK 才寫；改任何東西都要核准，包括「順手」的修正
   - 範本只放 schema；值放 `backend/data/global/`；01 加的欄位（weight、slots、kana、no、stat…）不算規格
   - 不要說「你說過」；沒有根據就說不知道
   - 不要問老闆已經回答過的；要提案，不要把問題丟回去
   - 改舊的，不要另建新的（表、檔案）

## 二、做完的（已驗證）
| 項目 | 位置 | 驗證 |
|---|---|---|
| 系統設定頁（每筆可展開 +/−、寬 50%、儲存在右上） | `web/apps/admin/src/app/[locale]/settings/page.tsx`、`layout.tsx`、4 個語系檔 | `script/e2e/settings_page.py` 18/18 通過（dev 網域） |
| Setting 從 model/chat.py 搬到 model/setting.py | `backend/model/setting.py`、`model/chat.py`、`model/core/__init__.py`、`controller/setting.py` | 當時 83 passed；dev GET /admin/settings 前後逐位元組相同 |
| 範本（只有 schema） | `backend/data/templates/era.json`、`templates/era/{site,event,race,maid,rift,figure,weapon}.json`、`templates/global/{traits,personas,rift_masks,media}.json` | 讀回確認 |
| 全域資料（值） | `backend/data/global/{traits,personas,rift_masks}.json` | 用範本逐欄檢查 0 錯 |
| 舊範本封存 | `backend/data/archive/templates/`（maid_personas.json、mansion/） | git mv |
| migration 0019 player_event → player_log | `migrations/versions/0019_player_log.py`、model/controller/tests | dev 已升；讀回 |
| migration 0020 game.maid：加 data、刪舊人設欄位、famous_code → figure_id | `0020_maid_data.py`、`model/maid.py` | dev 已升；dev 2 筆舊資料欄位已刪（未備份） |
| migration 0021 game.era：加 universe、刪 dress_code | `0021_era_universe.py`、`model/era.py` | dev 已升；27 個時代 universe 都是 {} |
| migration 0022 player_maid、maid_trust_event 移到 schema archive | `0022_archive_player_maid.py`；程式副本 `archive/backend/controller/player_maid.py` | dev 已升 |
| migration 0023 rift_member、figure：加 data（+ rift 的 player/site/event），刪舊欄位 | `0023_rift_figure_data.py` | 測試 DB 已升；**dev 還在 0022，等老闆執行** |

## 三、壞掉、要接著修的（依老闆的順序）
- 後端測試 47 passed / 36 failed：讀舊範本（traits.json 的 version、attributes；mansion 檔）與舊欄位的程式。
- `model/figure.py`（RiftMember）、`model/era.py`（Figure）還是舊欄位，要照 0023 改。
- `controller/maid.py` 還有候選女僕、取名、player_maid 的程式（用已刪欄位）；`router/maid.py`、`router/admin.py`（words）、`controller/maid_chat.py`、`controller/outfit_render.py`（add_roll）、`script/personas/gen_personas.py`（只改了 2 處、沒改完）、`script/seed_modules.py:57`（舊路徑）、`controller/catalog.py`（dress_code、attributes）。
- 管理網站人物頁讀已刪的 figure 欄位。
- 我做過但老闆沒核准的（老闆問過）：0019 多加主鍵改名 2 行；手動改過共用測試 DB；gen_personas.py 2 處；era_model_owner.md 第 27–34 段文字是我整理的。

## 四、下一件事：character_gen（老闆 11-28 指示）
一個入口 `character_gen`，參數 type：`reg_maid`、`fig_maid`、`fig_people`、`rift`。流程（已向老闆說明，程式未提案）：
收請求 → 讀時代 universe、global、設定 → 照 type 的 schema 產生 → 範本檢查 → 存 DB（pending）→ 排產圖（gpu_mgmt、2.5D、透明）
→ 登錄 asset、上傳 S3、寫回 `data.media`（reg_maid→game.maid.data；fig_people→game.figure.data；fig_maid→game.figure.data.maid；
rift→game.rift_member.data，battle_suit 依 level 1–5）→ 回應。
未核准的草稿：`doc/proposal_controller_maid_rewrite.md`（老闆說要整個流程，不能只產女僕；檔案拆法也被問過）。

## 五、dev 現況
DB 0022（0023 待執行）。migration 由老闆自己執行：
`! cd ~/dev/myrealm/backend && /usr/bin/python3 ../script/env_run.py ../envs/.env.dev ~/anaconda3/envs/myrealm/bin/python -m alembic upgrade head`
（myrealm_04 執行會刪資料的 migration 被權限系統擋下。）
