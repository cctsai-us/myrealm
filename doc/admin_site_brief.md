# 管理網站 session 的起點（2026-11-27，myrealm_01 整理）

這個 session 只做管理網站（`web/apps/admin`）和它要用的 admin API。依下面順序讀；遇到不一致，以老闆原話為準。

## 一、必讀（依序）
1. `CLAUDE.md`：老闆的規則。重點：
   - 改程式前先提案（給真正的程式碼，每行加註解），等老闆說 OK；
   - 一律 MVC：controller 不 import、不碰 DB；
   - 內容只放 DB／JSON／Redis，不寫死在程式裡；
   - 不刪任何圖；回覆用繁體中文，40 行以內；
   - 一次只問、只交一件事。
2. `doc/admin_managed.md`：**老闆指定要在管理網站管理的東西**，是這個 session 的工作清單。
3. `doc/era_model_owner.md`：老闆對「時代」資料模型的原話：
   - era → sites → events，加上 universe（race、maid、rift、figure、weapon）；
   - 每個項目都要有 4 種語言（en、ja、zh_tw、zh_cn）；
   - media 裡每一項都要有 order。
4. `doc/era_flow.md`：時代的產生流程。第 4 步是「在管理網站檢查全部顯示正確」。
5. `doc/proposal_admin_site.md`：管理網站的架構。
   - 網址 `mymaid-admin-dev1.yoii.ai`，放在 Cloudflare Access 後面；
   - Next.js 16 加 next-intl；
   - `/api/*` 轉到 4800，其他轉到 5000。

## 二、現況（我查過）
- **已有的頁面**：assets、maids、sites（時代、地點、Event）、figures。選單在 `src/app/[locale]/layout.tsx`。
- **選單有、但還沒做的頁面**：outfits、players、mansions、pbl、words、**settings**。
- **語系**：`src/i18n/locales/{zh-TW,zh-CN,ja,en}.json`。
- **API**：
  - 設定：`GET/PUT/DELETE /api/v1/admin/settings/{key}`，已經存在。
  - 刪女僕：`DELETE /api/v1/admin/maids/{id}`，11-27 新增，還沒 commit。
- **dev DB 的設定**：今天新增了 `level_stat_ranges`、`stamina_initial`、`rift_level_dist`、`new_maid_level`、`new_stat_range`；也改了 `new_maid_prompt`、`new_maid_negative`。完整清單見 `admin_managed.md`。
- **測試**：一定要從 dev 網域實際操作，不能只在 localhost 測。每個控制項都要用過，寫入後要從 DB 讀回確認。

## 三、建議先做的單一件事
**設定頁（settings）**：
- 現有的提案：`doc/proposal_settings_levels_v001.md`，頁面程式碼已經在裡面，還沒核准；
- 頁面列出全部設定，可以直接編輯 JSON、按儲存；
- 這一頁做好，`admin_managed.md` A 表裡大部分的設定都能在管理網站修改了。

## 四、之後的工作（照 `admin_managed.md`，一次一項，每項先提案）
- persona 範本的管理：所有女僕產生時從這裡隨機抽一個。
- `rift_level_dist`：每個時代各一份。
- 背景圖放大成 1290×2796：上傳、經 gpu_mgmt 放大、從中間裁切、存成 asset。可參考老闆的 `~/Downloads/mym8_bg_1290x2796.py`，以及 scratchpad 裡的 `bg/run_crop.py`。
- 時代頁照新的 universe 模型顯示女僕、人物、Rift 和他們的 media。這要等 myrealm_03 把資料寫進 DB 後才能做。

## 五、不要碰
- 本能寺的 era 資料和圖：myrealm_03 在處理，草稿在 `/media/cctsai/ai-data-02/cctsai/myrealm/era_work_20261127/`。
- 姿勢產圖：myrealm_03 在處理（`doc/pose_report.md`）。
- gpu_mgmt 的程式和 DB：屬於 0050tech。
