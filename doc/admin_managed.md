# 管理網站要能管理的東西（2026-11-27 起，依老闆指示累積）

原則（老闆）：所有內容都只能來自 DB／JSON／Redis，在管理網站上管理；程式裡不放任何內容。

## A. 老闆指定要放在管理網站的設定
| 設定 key | 內容 | 預設 | 來源 |
|---|---|---|---|
| `level_stat_ranges` | 女僕與 Rift 共用：等級 1–5（E、D、C、B、A），力量、智慧、耐力每級的範圍 | 每級 0～100 | 老闆 11-27 |
| `stamina_initial` | 女僕（含人物女僕、不屬於時代的女僕）與 Rift 產生時的 stamina（戰鬥體力，範圍 0～100，一天中會變動） | 60 | 老闆 11-27 |
| `rift_level_dist` | Rift 等級分布，每個時代一份；Rift 的等級就是他戴的面具 | L1:25、L2:13、L3:7、L4:4、L5:1 | 老闆 11-27 |
| `new_maid_level` | 新產生時的等級：`{"reg_maid": 1, "no_era_maid": 1, "figure_maid": 4}`（Rift 的等級＝面具，照 `rift_level_dist`） | 見左 | 老闆 11-27 |
| `new_stat_range` | 新產生時每個屬性（力量、智慧、耐力）的點數隨機範圍 | [0, 20] | 老闆 11-27 |
| personas（persona 範本） | 所有女僕產生時隨機抽一個；每個 persona 的內容（個性、說話方式、背景…）都要能在管理網站新增、修改 | 現有 `templates/maid/personas.json` 的內容 | 老闆 11-27 |
| `new_maid_negative`（已存在） | 女僕、人物、Rift 產圖的負面提示詞；11-27 加了不暴露、地上不要有東西 | 見設定 | 老闆 11-27 |
| `new_maid_prompt`（已存在） | 產圖提示詞；11-27 開頭加了固定鏡頭 | 見設定 | 老闆 11-27 |
| `super_player_id` | 沒帶 player 時，女僕的預設主人 | cctsai_super | 11-27 規則 4 |

## A2. 老闆指定要在管理網站做的功能
| 功能 | 內容 | 來源 |
|---|---|---|
| 背景圖放大成 1290×2796 | 上傳一張圖 → 經 gpu_mgmt 放大（RealESRGAN x4）→ 從中間裁成 1290×2796（不重畫）；選項：上下往外畫（老闆 mym8_bg_1290x2796.py 的做法）。結果存成 asset、可下載 | 老闆 11-27 |
| 姿勢（poses） | 姿勢新增／修改（4 語名稱、參考圖 → 骨架 pose_json）；女僕與 Rift 列表勾選多位 → 選姿勢 → 產圖（待審圖片）。結構見 doc/proposal_poses.md 第 2 版，暫不實作 | 老闆 11-27 |

## B. dev DB 裡已經有的設定（11-27 用 API 查過）
`chat_follow_nudge`、`chat_no_maid_reply`、`maid_chat_about`、`maid_chat_system`、`maid_name_max_len`、`maid_reroll_max`、`mansion_initial_rooms`、`new_maid_negative`、`new_maid_prompt`、`outfit_render_prompt`、`repair_minutes_by_grade`、`super_player_id`

## C. 管理網站目前的頁面（`web/apps/admin/src/app/[locale]/layout.tsx` 的選單）
| 選單 | 狀態 |
|---|---|
| assets（圖片）、maids（女僕）、sites（時代・地點・Event）、figures（主要人物） | 已做 |
| outfits、players、mansions、pbl、words、**settings（設定）** | 還沒做 |

## D. 待補
- 每有新的「可以在管理網站改」的東西，就加在 A 表，並寫明老闆是哪一天說的。

## 2026-11-29 新增（myrealm_07）
- 設定 `outfit_render_prompt_battle`：選到戰鬥服（outfit kind=battle_suit）時的換服裝出圖文字；參考照片只取風格，設計、顏色、細節都不同，不加標誌或文字。
- 設定 `render_loops`：出圖 worker 同時跑幾個工作（現在是 3；改了要重啟 worker）。
- 服裝（game.outfit）：管理站「女僕素材 → 服裝」分頁，分 1) 制服 2) 戰鬥服，可以新增、編輯、上傳參考照片；欄位 kind、names（4 語）、description（出圖文字）、reference_path。
- workflow config（設定頁卡片可編輯）：maid_base_anima、style_25d_anima、head_keep_25d（hires_scale、hires_denoise、hires_upscale_method、denoise）、pose_anypose（素體 model、animation、frame、body_yaw、尺寸）。
- 資料檔：`backend/data/global/poses/pose_sets.json`（站姿組、備戰組：姿勢、角度、拿掉包包的文字）、`backend/data/global/poses/team_layouts.json`（合照版面：每格位置、大小、前後、姿勢組、角度）。
- `wf.pose_anypose.config.card_color`（設定頁 workflow）：AnyPose 兩張輸入圖的底色，2026-11-29 起 `#808080`；白底會畫出假透明棋盤格。
- `wf.pose_anypose.config.mask_grow_px`（設定頁 workflow）：去背取交集時 AnyPose 輪廓往外放的像素，預設 3（保住髮梢）。
- `team_layouts.json` 的 `seam_px`、`seam_denoise`、`edge_erode_px`：合照接縫重畫的寬度、強度、去背收邊。
- `wf.pose_anypose.config.outfit_words`（設定頁 workflow）：AnyPose 帶入服裝的指令，`{words}` = 服裝文字；第 3 張圖 = 服裝參考圖（老闆 11-29：每一步都用服裝）。
- `wf.scene_25d_anima.config.lora_strength`（設定頁 workflow）：場景 2.5D 那一步女僕 LoRA 的強度；老闆 11-30：場景圖不用女僕 LoRA（會畫出人），設 0。
- `wf.head_keep_25d.config.outfit_placeholder`：2.5D 文字裡要換成服裝文字的那段（`her new outfit`）；沒有就把服裝文字接在後面。
- `wf.pose_anypose.config.outfit_words_worn`：來源圖已穿這套服裝時，AnyPose 只用文字帶入服裝（不加第 3 張圖）；`model/animation/frame/body_yaw` = 換服裝與新女僕的預設姿勢（老闆 11-29：站姿＋正面）。
- 拉霸畫面（`home`）的文字 `menu_home`、`menu_maids`、`menu_battlefield`、`menu_agency`、`menu_more`：右上角 ☰ 選單的五行名稱，四種語言（老闆 11-29：分頁收進選單）。
- 「信」「場景」畫面（`letter`、`scene`）：信封 → 信 → 裂痕 3 頁 → 第 3 頁 GO! 的版面、框圖、`styles.blur_under_overlay`；「場景」的文字 `go`。
- `figure_prompt`、`figure_negative`（設定頁）：時代人物底圖的文字範本，`{gender}`、`{look}`（look 各欄「欄名: en」）、`{outfit}`（`traits.normal.inner.en`）由 era.json 帶入（老闆 11-30）。
- `figure_lora`（設定頁）：人物產圖用不用女僕 LoRA：`head_only` = 只在 2.5D 那一步、`none` = 都不用；產圖請求可帶 `lora` 覆蓋（老闆 11-30 A/B 測試）。
- `wf_groups`（設定頁）：設定頁「出圖 workflow」表的分組，每組有 `code`、4 種語言的 `name`、`keys`（步驟）；沒列進任何組的步驟自動歸到「其他」（老闆 12-03）。
- `settings_groups`（設定頁）：設定頁最上方表格的分組，每組有 `code`、4 種語言的 `name`、`keys`；沒列進任何組的設定自動歸到「其他」（老闆 12-03）。
- `rift_mask_negative`（設定頁）：Rift 戴面具的圖，加在 `figure_negative` 後面的負向文字，例如 `eyeball, pupil, iris, eye white, human eyes`（老闆 12-03 試做 14：面具後面不要眼球）。
- `rift_mask_keep`（設定頁）：Rift 戴面具的其他格子從核准的面具正面開始時，Gemma 先描述圖 1 的面具（`ask`，頭部取高度 `head_share`），用 `words`／`anypose` 取代 `rift_masks.json` 的面具文字，2.5D 加 `negative`（老闆 12-02 試做 6）。
- 設定 `era_image_sets`：每個時代的圖組數 X（老闆 11-30，預設 5）。每位玩家第一次遇到某個時代時抽一個 k（1..X，存在 `game.player_era`），這個時代的女僕和斷紋都用第 k 套圖；斷紋、事件、等級所有玩家一樣（era.json）；可用時代代碼另設。
- 設定 `season_months`：月份→季節（老闆 12-01，預設 春 3–5、夏 6–8、秋 9–11、冬 12–2）。`POST /admin/maids/global` 的可選參數 `date` 用它換成季節，新的非時代女僕第一張圖就穿那一季的便服；沒給 date 就從她 4 季裡隨便挑一套。
- 非時代女僕便服池 `global/maids.json` 的 `traits_pool.female.normal`：{季節: {城市: [套]}}，4 季 × 台北、東京、首爾、紐約、巴黎、米蘭（老闆 12-01，Meshy 72 套 + 舊 4 套）；每位女僕每季從所有城市抽 1 套。
- admin「對戰」頁（老闆 12-01，`/battle`，選單在「拉霸機」下面）：
  - 設定 `battle_rules`：回合數、每場分鐘數、基礎傷害、傷害浮動、基本命中率、智慧對命中的影響、爆擊係數、爆擊倍率、偏好屬性加成（事件 `prefer`）、加速每剩一分鐘的寶石數。勝負由 `controller/battle.py simulate()` 在按 Go! 時決定（有種子，可重算），模擬器用同一份。
  - 設定 `battle_rewards`：勝利／撤退的金幣（× 任務經費）、寶石、扭蛋；包袱 4 個（大中中小）、可開數、每級內容與權重，頁面顯示公開機率。
  - 對戰紀錄：`game.battle`（migration 0037）。
- 上方列（拉霸畫面 `home` 樣式）：`fly`（獎勵飛行時間、間隔、金幣枚數）、`badges`（⚔／🥚 角標顏色）；`hud_attack_icon`、`hud_egg_icon` 兩個圖示。
- ~~事件金庫（老闆 12-01）~~ 老闆 12-02 取消：沒有事件金庫，每位玩家只有一個金庫 = 錢包（上方列的金幣，拉霸贏的也算）。即時訊息 `alert_robbed`（拉霸畫面文字，4 種語言）。上方列搜寶 🗝 計數（`hud_raids`、`badges.raid`）。
- 女僕生命週期（老闆 12-01，migration 0039）：玩家第一次進入時代時，從 era.json `universe.starter.list` 隨機分 `starting_maids`（5）位；打贏事件後依 `offer_rules` 由一般女僕（reg-maid）或第 1、2 頁的人物女僕來問雇用（`game.maid_offer`，有期限）；每天依 `maid_wage_by_level` 扣薪水，連續 `unpaid_days_to_leave` 天付不出就離開；訓練依 `training_rules`（每級費用、時數、加點、每小時寶石）；體力依 `stamina_regen_per_hour` 回復。以上數字由老闆在 admin 設定，未設定時：不扣薪、不離開、不邀約、不能訓練、體力不回復。
- 搜寶照出擊做（老闆 12-02，migration 0045）：按 🗝 → 出擊準備選女僕 → Go!，對象由遊戲挑（玩家不能選、看不到冷卻）；結束才顯示偷到多少，金幣從對方錢包直接進我的錢包。設定 `raid_rules`（admin 對戰頁「搜寶」分頁，附試算）：`minutes` 搜寶時間、`cooldown_hours` 被偷過幾小時內不再被挑、`min_coins` 錢包至少多少才被挑、`defense` 金庫防禦（公式的 D，保險箱功能前大家一樣）、`victim_weights.friend` 搜寶者的好友被挑中的倍數、`formula` 偷走金額公式（變數 coins D S I E T S_max I_max E_max T_max）。女僕 4 項能力照 `battle_rules.stat_formula` 變化。
- 遊戲內好友（老闆 12-02，migration 0043）：在搜寶清單、搜寶結果、被搜通知按「＋好友」，或輸入對方的好友碼（12 個英文字母）；對方接受才成立；跟 LINE 好友無關。設定 `friend_rules`（admin 對戰頁「好友」分頁）：好友上限 `max`、同時送出的邀請上限 `pending_max`（空白＝不限）、`npc`（勾選＝加 NPC 直接成為好友，老闆 12-02 先開著）。畫面文字：`friends` 畫面（30 則）、home 的 `menu_friends`、`alert_friend_request`。
- 即時推播（老闆 12-02）：每個打開的遊戲一條 WebSocket（`/api/v1/player/live`，先用 LINE token 換 60 秒一次性票券），伺服器只送提示（friends、alerts、vaults、maids、setting），畫面再用 API 重讀；4 個 API worker 共用一個 Redis 頻道 `myrealm:live`（玩家多了再改每人一個頻道）。設定 `live_rules`（系統設定）：每人同時連線數 `max_sockets`（超過關最舊的）、每分鐘票數 `tickets_per_min`、收到訊息上限 `max_msg_bytes`、允許的網域 `origins`。停權時連線立刻關閉。
- 戰利品要領取＋女僕能力公式（老闆 12-02，migration 0044）：打贏後金幣、寶石、4 個包袱不自動入帳，要在 `battle_rules.claim_minutes`（預設 720 = 12 小時；空白 = 不過期）內按「領取」／開包袱，過時消失；期限在戰鬥結束那一刻寫進那場戰鬥。每場遊戲後女僕 4 項能力（含體力）的新數值由 `battle_rules.stat_formula`（每項一條公式，admin 對戰頁「規則」分頁編輯、「模擬」分頁試算；變數 won rounds rounds_max S I E T S_max I_max E_max T_max fS fI fE fT P fP T_left）決定，攻方與守方女僕都套用；裂隙怪照 era.json，不變。戰鬥結束前 API 不送輸贏、timeline、賽後數值。畫面文字：對戰 `claim`、`claim_left`、`claim_gone`，版位 `claim`；我的戰場 `unclaimed`、`empty`、`collect`、`open_n`。
- NPC 玩家（老闆 12-01）：`game.player.kind = npc`；`npc_rules`（開關、時代、每輪分鐘、起始金幣、是否偷真人、各行動機率）；admin API `POST /admin/npc`、`GET /admin/npc`、`POST /admin/npc/tick`；每日結算 `POST /admin/maids/daily`。背景工作 `worker/daily.py`、`worker/npc.py`（服務尚未建立，需老闆同意）。
- 經濟模擬（老闆 12-01）：admin「經濟模擬」頁（`/econ-sim`）。已儲存的模擬存在 `game.econ_run`（migration 0041：名稱、參數＋當時情境、結果），頁面上可載入、刪除。日薪 1–5 級、欠薪天數、勝率、天數、次數、拉霸模式都在頁面上填（不存）；情境清單在設定 `econ_scenarios`（頁面「儲存情境」）；「套用這組日薪」才寫入 `maid_wage_by_level`、`unpaid_days_to_leave`。計算 `POST /admin/econ-sim/run`（只讀，不寫）：拉霸、出擊獎勵、包袱、搜寶公式、任務經費都讀現有設定與 era.json。
- 玩家圖片小檔（老闆 12-01，migration 0042）：圖片**核准時**自動在 S3 原檔旁存 WebP 小檔 `<key>.w<寬>.webp`，`game.asset.sizes` 記錄已存的寬度。設定 `image_sizes`：`widths`（例如 [512, 1024]）、`default`（玩家 `GET /api/v1/assets/{id}` 沒帶 `?w=` 時用的寬度）、`quality`（WebP 品質）。`?w=0` 取原檔。設定改了寬度後，後台 S3 補傳（`POST /admin/assets/sync-s3`）會替已核准的圖補上缺的尺寸。簽名網址在 `MEDIA_URL_TTL_S` 時段內固定不變，瀏覽器可快取。
- 我的莊園 › 都市管理（owner 12-02）：setting `metro_rules`（人口下限、都市數、必含都市、每都市地標數、都市／地標類型、排除類型、Gemma 指令）；資料 `backend/data/estates/metros.json` + setting `metros`（含移除的地標，removed: true）
- 玩家 › 分配非時代女僕（owner 12-02）：選時代、數量（預設 setting `starting_maids`）、勾選或隨機；勾選＝持有；沒在遊戲中用過（出擊／搜寶、主要女僕、訓練）的取消勾選即刪除
- 對戰 › 測試 › 指定結果（owner 12-02，12-03 搬到測試分頁）：測試員設定 `tester_settings.slot_fixed_spins` = [{n, reels}]，測試員勾選後第 n 次轉動固定開出這 3 格（照賠率表發獎），沒列到的轉次照常隨機；一般玩家的 `slot_fixed_spins` 為空；存檔時檢查轉次不重複、3 格都是 slot.json 的符號
- 玩家 › 測試員（owner 12-02，migration 0046 `player.tester_since`）：勾選＝從現在起重算轉次（下一轉是第 1 轉，配合拉霸機指定結果）；再勾一次重新開始；取消＝一般玩家
- 出擊準備自動打開：設定 `sortie_after_spin` = all（每轉之後）／sword（轉出出擊時）／none（不自動打開，玩家點出擊徽章；owner 12-02 設為 none）
- 對手戰鬥姿勢替代圖：設定 `foe_pose_fallback` = {"mode":"random"}（從已核准的 *battle_fight_l 隨機一張）／{"mode":"fixed","asset_id":"…"}（固定一張）；未設 = 不顯示；對戰畫面不再用設計稿（owner 12-02）
- 出擊結果福袋數：設定 `battle_rewards.bundles.tiers` 的個數（owner 12-02 改成 3 個：big / mid / small）；可開數 `bundles.pick`
- 對戰 › 測試（owner 12-03）：設定 `tester_settings` = {設定名稱: 測試員用的值}，例 {"battle_rules": {"minutes": 0.2}, "raid_rules": {"minutes": 0.2}, "slot_fixed_spins": [...]}；勾選測試員的玩家讀設定時（`controller/setting.py for_player`）用這裡的值，物件只覆蓋有寫的欄位，留空 = 照一般設定；測試員和一般玩家只差這些設定值，遊戲邏輯與畫面相同；存檔時每個值照一般設定的檢查
- 測試員登入碼（owner 12-03）：後台 API `POST /api/v1/admin/players/{id}/tester-login` 發一個 `tst_` 開頭的短效登入碼給已勾選測試員的玩家，測試瀏覽器用它代替 LINE 登入；有效時間 = 設定 `tester_login_minutes`（分鐘）；只在 env `TESTER_LOGIN=1`（dev、qa）有效，prod 不設；取消測試員後登入碼立即失效
