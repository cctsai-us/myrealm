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
- `wf.head_keep_25d.config.outfit_placeholder`：2.5D 文字裡要換成服裝文字的那段（`her new outfit`）；沒有就把服裝文字接在後面。
