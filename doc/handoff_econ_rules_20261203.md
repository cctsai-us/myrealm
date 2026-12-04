# 交接：經濟與規則（myrealm_05 → 新的 session，2026-12-03）

新的 session 專門負責 MyM8 的**經濟模型與遊戲規則**：數值、公式、設定、模擬，以及找出規則漏洞。
先讀 `/home/cctsai/dev/myrealm/CLAUDE.md` 和 `/home/cctsai/dev/myrealm/doc/handoff.md`，那裡的規則全部適用。
其中特別重要的幾條：
- 數值一律由老闆決定。你只能列出選項和影響，不能自己挑。
- 寫入設定或 JSON 前，要先問老闆。
- 不寫死任何資料。
- 4 種語言。
- MVC。
- 每一則回覆最多 40 行，一次只問一個問題。

## 1. 範圍
- **要做**：
  - 調整並說明這些設定和公式：金幣、寶石、鑰匙、Attack／Raid 次數、體力、薪水、拉霸賠率、對戰、Raid、NPC、訓練、聘用。
  - 用模擬驗證經濟，找出漏洞：通膨、卡死、沒有回收機制、不能玩下去的狀態。
  - 提案讓老闆決定。
- **不要做**：
  - 美術和產圖：交給 art session 或 myrealm_05。
  - 畫面版面：放在 `backend/data/screens/*.json`。
  - e2e 測試工具本身：myrealm_05 正在做「測試報告」分頁。
- **不要碰**：sanguo（三國）的資料、honnoji 的資料、`backend/data/templates/`、gpu_mgmt。

## 2. 規則在哪裡
- **設定**：存在 DB 的 `game.setting` 表。程式一律用 `controller/setting.py` 的 `get()` 讀取。
  - 後台改設定：https://mymaid-admin-dev1.yoii.ai/zh-TW/settings
  - 對戰相關也可以在 https://mymaid-admin-dev1.yoii.ai/zh-TW/battle 改。
- **經濟相關的設定**（程式裡有讀取的）：
  - battle_rules、battle_rewards、raid_rules、sortie_maids、foe_pose_fallback
  - stamina_max、stamina_regen_per_hour（**DB 裡沒有這個值，所以體力不會恢復**）
  - maid_wage_by_level、unpaid_days_to_leave、training_rules、offer_rules、starting_maids、level_stat_ranges、maid_reroll_max
  - npc_rules、friend_rules、season_months、econ_scenarios、metro_rules
  - tester_settings、sim_settings：測試員和模擬玩家只在這裡和一般玩家不同，**遊戲邏輯與畫面完全一樣**。
- **拉霸**：
  - 檔案 `backend/data/global/slot.json`，後台頁面 https://mymaid-admin-dev1.yoii.ai/zh-TW/slot
  - 12-03 老闆把 `key_three` 改成 +5 Raid。
  - 拉霸不再觸發 Attack。
- **程式**（都在 `backend/controller/`）：
  - 對戰與 Raid：`battle.py`、`raid.py`、`sortie.py`
  - 女僕：`maid_state.py`（體力）、`maid_life.py`（起始女僕、薪水、離職）
  - 其他：`slot.py`、`npc.py`、`econ_sim.py`、`friend.py`
- **說明文件**：`/home/cctsai/dev/myrealm/doc/admin_managed.md`。每個後台可以調的項目都要記在這裡，新的項目也要馬上加進去。

## 3. 老闆已經決定的事（不要再問）
- **金庫**：每位玩家只有一個金庫，就是錢包，也就是上方列的金幣。
  - 被 Raid 時要在 X 分鐘內領回。
  - 目前守衛沒有效果，以後會影響 Raid。
  - 詳見記憶 vault-guard-model。
- **戰利品**：打贏後要按「領取」才會入帳，期限是 `battle_rules.claim_minutes`。
- **Raid 和 Attack 的名稱**：從現在起 4 種語言都用英文。
- **Raid 的對象**：對方的莊園（Estate）。
  - 莊園功能是 12-02 的規劃：大富翁式，5 區 × Lv.1-5，有維護衰減。詳見記憶 estate-feature。
- **NPC 玩家**：頭像是預設的圓形加識別字。真人玩家用自己的頭像。

## 4. 待決定或已知問題（從這裡開始）
1. **體力不會恢復**：`stamina_regen_per_hour` 沒有設值。恢復速度由老闆決定。
   - 讀取的程式在 `maid_state.py:27`。
2. **`_foe` 會挑到體力 0 的對手**：在 `battle.py:367-377`，對戰一開始就結束。修法要提案。
3. **體力 0 的女僕也能按 Go!**：伺服器回 409。修法是在 `game/src/Sortie.tsx:70` 讓按鈕變灰。
4. **新的模擬玩家沒有女僕**：只能拉霸和看信，所以經濟模擬不完整。起始女僕怎麼給，由老闆決定。
5. **戰鬥中體力變化沒有動畫**：這是缺少的功能。

## 5. 驗證工具
- **經濟模擬頁**：https://mymaid-admin-dev1.yoii.ai/zh-TW/econ-sim
  - 結果存在 `game.econ_run`，程式是 `controller/econ_sim.py`。
- **瀏覽器模擬（真的點遊戲）**：
  - 指令：`script/e2e/run.sh sim --players N --minutes M --flow random`
  - 隨機行為的權重在 `script/e2e/flows/random.json`。
  - 結果和報告存在 `/media/cctsai/ai-data-02/cctsai/myrealm/e2e/<時間>-sim/`。
  - 問題分類規則在 `script/e2e/issues.json`。
- **測試員**：tester 58558e，用 `script/e2e/run.sh --tester 58558e --flow sortie|spin`。
- 測試只動自己建立的資料，不呼叫付費 API。
