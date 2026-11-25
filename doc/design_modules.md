# 設計：女僕、館、會員、PBL 模組（2026-11-22）

老闆：「get an agent to create db schema for the gen'd maids and the code to be ready, as well as the mansions, and members + the PBL」。
所有資料表都在 `game` schema；主鍵 uuid7（App 產生）；時間一律 BIGINT unix 毫秒（`sys.now_ms()`）。
選項、名稱、提示詞、上限等資料都放 DB（`game.setting` 或目錄表），由管理 API 匯入，程式和 migration 裡不寫死。

## 1. Migration

| 版本 | 檔案 | 內容 |
|---|---|---|
| 0003 | `0003_member.py` | `member`、`member_consent`、`player_event` |
| 0004 | `0004_maid.py` | `word_block`、`maid_candidate_set`、`maid_candidate`、`player_maid`、`maid_trust_event`、`outfit`、`maid_outfit` |
| 0005 | `0005_mansion.py` | `mansion`、`mansion_room` |
| 0006 | `0006_asset.py` | `asset`（女僕、服裝、館共用）＋ 不可改的觸發器 |
| 0008 | `0008_maid_reroll.py` | 重抽：`maid_candidate_set.roll_no`、狀態 rerolled |
| 0009 | `0009_maid_pool.py` | 全服共用的 `maid`；候選人改指向女僕；素材改成刪主人只切關聯、加 `origin` |
| 0007 | `0007_pbl.py` | `point_kind`、`point_txn`（只能新增）、檢視表 `point_balance`、`badge`、`player_badge`、`leaderboard`、`leaderboard_snapshot` |

## 2. 會員（members）

| 資料表 | 欄位 | 為什麼 |
|---|---|---|
| `member` | `player_id`(PK→player)、`status`(active/suspended/left)、`joined_at`、`last_active_at`、`locale`、`notify_push`、`quiet_from_min`、`quiet_to_min` | 建在 `player` 之上，一人一列。`last_active_at` 在每次「登入」（新的 LINE token 第一次驗證）時更新；`player.last_seen_at` 則是每個請求都更新。勿擾時段用「當天第幾分鐘」。 |
| `member_consent` | `player_id`、`kind`、`version`、`granted`、`at` | 同意紀錄只新增不覆蓋（看得到歷史）；目前狀態＝每個 kind 最新一筆。kind 是自由字串（例如 terms、privacy、push）。 |
| `player_event` | `player_id`、`kind`、`at`、`detail`(≤4 KB) | 照 `proposal_events.md`：登入由後端自動記；行為由前端 `POST /events` 送。 |

不存：身分證、地址、電話、收入、健康、宗教、政治、IP。

## 3. 女僕（generated maids，全服共用，0004＋0008＋0009）

老闆 2026-11-22：「the same maid, if not taken, can show up for selection again」。女僕是全服共用的身分，不是每位玩家各抽一份。

| 資料表 | 重點欄位 | 為什麼 |
|---|---|---|
| `maid` | `archetype`、`default_name`、`registry_no`、`image_seed`、`source_seed`、`traits_version`、`personas_version`、`height_cm`、`signature_hex`、`rare`、`look`、`about`、`personality`、`profile`(JSONB) | 每位女僕一列（外觀＋about＋個性快照，`gen_personas.roll_set` 產生），圖片掛在她身上。永遠不刪。 |
| `maid_candidate_set` | `player_id`、`roll_no`、`status`(open/chosen/rerolled)、`seed`、版本 | 玩家的一組候選人。重抽上限＝setting `maid_reroll_max`（老闆：3 次，共 4 組）；`roll_no` 每位玩家唯一。 |
| `maid_candidate` | `set_id`、`maid_id`、`slot`、`archetype`、`open` | 哪一組給了哪四位。`open`＝這組還開著；同一位女僕同時只能在一組開著的候選名單裡（部分唯一索引）。 |
| `player_maid` | `player_id`、`maid_id`(唯一)、`name`(主人取的 {女僕名})、`is_active`、`chosen_at`、`trust` | 一位女僕同時只屬於一位玩家。 |
| `maid_trust_event`、`outfit`、`maid_outfit`、`word_block` | 同前 | 信賴值紀錄、服裝、禁用詞。 |

女僕的狀態不另外存，由資料推出來（都會隨玩家刪除連帶清掉，所以不會不一致）：
- **taken**：有 `player_maid` 指向她。
- **offered**：在某組開著的候選名單裡。
- **available**：其他情況。落選的三位、被重抽換掉的四位、刪帳號玩家的女僕，都自動回到 available。

給候選人的方法（`controller/maid.py _pick`）：
1. 依 personas.json 的原型順序，每個原型從 available 的女僕裡隨機挑一位（`FOR UPDATE SKIP LOCKED`，同時兩人不會挑到同一位），四人的 `unique_in_set` 屬性不能重複。
2. 池子裡挑不到時，用 `roll_set` 抽新的一組，四位都存進池子，只拿缺的原型；其他人留在池子。
3. 試 10 次還湊不齊，就整組用新抽的（一組新抽的四人本來就不重複）。
4. 重抽時，剛被換掉的四位不會出現在新的一組；以後可以再出現。

重抽：`POST /maid/candidates/reroll`；`GET /maid/candidates` 回傳 `rerolls_left`。**前端：`rerolls_left` 為 0 時不顯示重抽按鈕**（前端還沒做）。

玩家端只回傳白名單欄位（`maid_view`）：角色、年齡、表情、檔案卡、面試台詞、個性（traits、speech、remonstrance、signature_move、catchphrase）、about、外觀。`backstory`（affiliation、reason、ch7_secret、relation_to_former_master）、`cover`、`deepened` 等劇情秘密在劇情解鎖前，任何玩家 API 都不回傳；`tests/test_secrets.py` 逐一呼叫每個玩家端點檢查欄位名稱與秘密文字。之後劇情解鎖要另外設計。

## 4. 館（mansions）

| 資料表 | 重點欄位 | 為什麼 |
|---|---|---|
| `mansion` | `player_id`(唯一)、`seed`、`full_name`(唯一)、`name`、`number`、`destination_id`、`style_id`、`coastal`、`traits_version`、`detail`、`rooms`、`floor_plan`(JSONB) | 第一次呼叫時用 `gen_personas.roll_mansion` 抽；館名・編號全服唯一，撞名就換種子重抽。`full_name` 也是排行榜上顯示的名字（不公開 LINE 名稱）。 |
| `mansion_room` | `mansion_id`、`room`、`floor`、`slot`、`zh`、`state`(locked/unlocked)、`unlocked_at` | 平面圖每一格一列。一開始解鎖哪些房間由 setting `mansion_initial_rooms` 決定。 |

## 5. 素材（asset，女僕與館共用）

`asset`：`kind`(full_body/face/outfit/exterior/floor_plan/room)、`maid_id`/`outfit_id`/`mansion_id`、`origin`（登錄時記下屬於誰：女僕的登錄編號、服裝代碼、館名與種子）、`path`(唯一，必須在 `ASSET_ROOT`＝`/media/cctsai/ai-data-02/cctsai/myrealm/assets/` 底下)、`sha256`（伺服器讀檔自己算）、`model`、`seed`、`prompt`、`style`、`variant`、`width`、`height`、`gpu_job_id`、`status`(pending/approved/rejected)、`review_note`、`reviewed_at`。

老闆 2026-11-22：已核准的素材永遠保留。三個歸屬欄位都是 `ON DELETE SET NULL`：玩家刪帳號（館跟著刪）時素材不刪，只把關聯切開，`origin` 還記得是誰的。

DB 觸發器 `game.asset_guard`：
- 任何素材的內容欄位（path、sha256、prompt…、origin）不能改。
- 歸屬欄位只能改成 NULL（切開），不能改指到別人。
- approved 不能 DELETE；approved、rejected 的審核欄位不能再改；pending 可以審核。
- TRUNCATE 一律擋。

玩家端只看得到 approved；`GET /api/v1/assets/{id}` 回傳檔案（只限 approved）。

## 6. PBL（點數、徽章、排行榜）

| 資料表 | 重點欄位 | 為什麼 |
|---|---|---|
| `point_kind` | `key`、`name`、`note`、`active`、`sort` | 點數種類（家門資源：資金、知識、聲望…）由管理 API 匯入。 |
| `point_txn` | `player_id`、`kind`、`delta`(≠0)、`balance_after`(≥0)、`reason`、`idem_key`、`at` | 只能新增的帳本：觸發器擋 UPDATE、TRUNCATE，DELETE 只允許刪除玩家時連帶刪除。寫入時鎖住該玩家那一列，`balance_after` 不會算錯、不會變負數。同一玩家同一個 `idem_key` 只記一次（重送不會重複加點）。 |
| `point_balance`（檢視表） | `player_id`、`kind`、`balance`、`txns`、`last_at` | 餘額＝帳本加總。 |
| `badge` / `player_badge` | `key`、`name`、`description`、`icon_path`、`active`、`sort` / `player_id`、`badge_id`、`earned_at`、`reason`、`awarded_by` | 徽章目錄由管理 API 匯入；同一徽章一人只得一次。已有人得到的徽章不能刪，只能停用。 |
| `leaderboard` | `key`、`name`、`point_kind`、`periods`(weekly/monthly/all_time)、`tz`、`size`、`active`、`sort` | 排行榜定義由管理 API 匯入。分數＝期間內該點數「賺到」的總和（只算正數，花掉不扣名次）；同分先達到的人排前面；停權的會員不上榜。 |
| `leaderboard_snapshot` | `leaderboard_id`、`period`、`period_key`(2026-W47、2026-11、all)、`starts_at`、`ends_at`、`rows`、`taken_at` | 本期排名即時計算；過去的期間如果有快照就用快照（由管理 API 凍結）。 |

## 7. LINE 聊天改用玩家選的女僕

- 系統提示＝setting `maid_chat_system`，填入玩家選的女僕的快照（個性、角色）與主人取的名字；再接上 setting `maid_chat_about`（關於她：生日、喜歡…）。
- setting `default_archetype` 已刪除（DB 與 script/seed_settings.py）。
- 還沒選女僕：回覆 setting `chat_no_maid_reply` 的固定文字，不呼叫 AI。

## 8. API（前綴 /api/v1；錯誤格式 `detail={"code","message"}`）

玩家（`Authorization: Bearer <LINE ID token>`）：

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/maid/candidates` | 我的四位候選人（第一次呼叫時抽） |
| POST | `/maid/candidates/reroll` | 重抽（超過上限回 400 maid.reroll_limit） |
| POST | `/maid/choose` | `{candidate_id, name}`：選女僕並取名（檢查長度、禁用詞） |
| GET | `/maid` | 我的女僕（名字、信賴值、服裝、圖） |
| PUT | `/maid/outfit` | `{outfit_code}`：換上已解鎖的服裝 |
| GET | `/mansion` | 我的館（第一次呼叫時抽）、房間狀態、圖 |
| GET / PATCH | `/member` | 我的會員資料／改語言、通知設定 |
| POST | `/member/consents` | `{kind, version, granted}` |
| POST | `/events` | 行為事件，一次最多 50 筆，每筆 detail ≤ 4 KB |
| GET | `/me/points` | 各種點數餘額＋最近 20 筆 |
| GET | `/me/badges` | 所有徽章與我是否得到 |
| GET | `/leaderboards`、`/leaderboards/{key}?period=weekly&period_key=` | 排行榜列表、某榜某期（含我的名次） |
| GET | `/assets/{id}` | 已核准素材的檔案（不需登入，給 `<img>` 用） |

管理（`X-Admin-Key`）：

| 方法 | 路徑 |
|---|---|
| GET/PUT/DELETE | `/admin/settings`、`/admin/settings/{key}` |
| GET/POST/DELETE | `/admin/words`、`/admin/words/{word}` |
| GET/PUT | `/admin/outfits`、`/admin/outfits/{code}` |
| POST | `/admin/maids/{player_maid_id}/outfits`、`/admin/maids/{player_maid_id}/trust` |
| GET/POST/DELETE | `/admin/assets`、`/admin/assets/{id}`；POST `/admin/assets/{id}/approve`、`/reject` |
| POST | `/admin/mansions/{mansion_id}/rooms/{room}/unlock` |
| GET/PATCH | `/admin/members/{player_id}` |
| GET/PUT | `/admin/point-kinds`、`/admin/point-kinds/{key}`；POST `/admin/points` |
| GET/PUT/DELETE | `/admin/badges`、`/admin/badges/{key}`；POST `/admin/badges/{key}/award`；DELETE `/admin/players/{player_id}/badges/{key}` |
| GET/PUT/DELETE | `/admin/leaderboards`、`/admin/leaderboards/{key}`；POST `/admin/leaderboards/{key}/snapshots` |

## 9. 匯入資料

`script/seed/*.json`（繁中）＋ `script/seed_modules.py`，透過管理 API 匯入：新 setting、禁用詞、點數種類、徽章、排行榜。
