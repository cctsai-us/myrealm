# 時代定義的流程（老闆 2026-11-27，交付物）

老闆原話：
> WHEN AN ERA IS DEFINED, 1) SITES, EVENTS, FIG INCL FIG-MAIDS, RACE, WEAPONS SHOULD BE CREATED FIRST. 2) CODE TO GEN REG VALUES FOR REG-MAIDS, RIFTS, AND FIG-MAIDS (IF NEEDED), 3) GEN NORMAL AND BATTLE SUIT IMAGES FOR ALL MAIDS AND RITS, UPLOAD TO S3, THEN UPDATE JSON WITH MEDIA URLS. 4) CHECK IN ADMIN PAGE IF THEY ALL SHOW UP CORRECTLY.

模型定義見 `doc/era_model_owner.md`，管理網站要能改的設定見 `doc/admin_managed.md`。

## 1. 先建立固定的部分（era.json）
- `sites[]` → 每個 site 的 `events[]`：時代產生時兩者都要有。
- `universe.figure[]`：歷史人物，含人物女僕（有 `maid` 的那幾位）。固定不變。
- `universe.race`：`allow`（膚色、髮色、瞳色）與 `negative`。
- `universe.weapon[]`。
- `universe.maid.traits_pool`、`universe.rift.traits_pool`（look、normal、battle_suit）、`universe.rift.mask`（5 級）。
- 每一個項目都要有 4 種語言：en、ja、zh_tw、zh_cn。

## 2. 程式產生數值（一般女僕、Rift，人物女僕需要時）
- 人數：一般女僕 = Rift = Event 數，每個 Event 一位。
- 等級：
  - 一般女僕和不屬於時代的女僕：`new_maid_level`；
  - 人物女僕：4；
  - Rift：照該時代的 `rift_level_dist` 分配，等級就是面具。
- 數值：力量、智慧、耐力各從 `new_stat_range`（預設 [0,20]）隨機；stamina = `stamina_initial`（預設 60）。
- persona：所有女僕都從 persona 範本隨機抽一個（範本在管理網站管理）。Rift 沒有 persona。
- 外觀：從 traits_pool.look 抽；時代的 `race.allow` 只蓋過不被允許的值。
- 服裝（normal、battle_suit 各一套）：
  1. 先找 `suit: true`，有的話隨機抽一套。
  2. 沒有才用 `suit: false`，按部位抽。
- 人物女僕：先照上面抽，她自己寫的部位蓋掉重疊的，沒寫的接上。
- Rift：`battle_suit` 留空；打鬥時穿原本的便服，戴上他等級的面具。
- 一般女僕和 Rift 每次都會重新產生，人物不變。

## 3. 產圖、上傳、寫回
- 每位女僕和每位 Rift 各產兩張：normal、battle_suit（Rift 的 battle_suit = 戴面具）。
- 全部經過 gpu_mgmt 產圖，並做 2.5D 處理；每張都保留，不刪除。
- 上傳到 S3，把網址寫回 era.json 的 `media`。media 裡每一項都是 `{order, asset_id, url}`。
- Event 有 3 張圖，放在 `media.images`。

## 4. 在管理網站檢查
- 打開管理網站，確認每個時代、地點、Event、女僕、Rift、人物和他們的圖都正確顯示。

## 進度（2026-11-27）
| 步驟 | 狀態 |
|---|---|
| 1 本能寺 era.json 草稿 | 草稿在 scratchpad `era_fix/honnoji_era_proposed.json`（Mac：`~/Downloads/`），還沒取代 repo 的檔案 |
| 設定寫進 dev DB | 已完成：level_stat_ranges、stamina_initial、rift_level_dist、new_maid_level、new_stat_range（API 寫入並讀回確認） |
| 2 產生數值 | 進行中 |
| 3 產圖、上傳 S3 | 未開始 |
| 4 管理網站檢查 | 未開始 |
