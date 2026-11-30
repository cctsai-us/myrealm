# 提案：controller 不再直接碰 DB（2026-11-27）

做法照現有 Repo 的寫法（EraRepo / PlayerRepo：一個類別、`__init__(db)`、一個方法一件事、commit 與 rollback 都在 Repo 裡）。
controller 只留判斷與組回傳，不再 import sqlalchemy 的 select / insert / func / text / IntegrityError。
行為、API、回傳完全不變；現有測試不改，全部要通過才算完成。方法名稱都是提案，你可以改。

## 1. 檔案結構
```
backend/model/maid.py           改：加 MaidRepo（maid、候選、玩家女僕、信任、服裝、禁字）
backend/model/pbl.py            改：加 PblRepo（點數、徽章、排行榜）
backend/model/era.py            改：EraRepo 加 3 個查詢（era 女僕要用）
backend/controller/maid.py      改：54 處改呼叫 MaidRepo
backend/controller/pbl.py       改：44 處改呼叫 PblRepo（RANK_SQL 搬進 model/pbl.py）
backend/controller/outfit_render.py 改：10 處改呼叫 EraRepo / MaidRepo / PlayerRepo
backend/controller/line_webhook.py  改：SessionLocal → 現有 get_db()
```
沒有新檔案、沒有新表、沒有 migration。

## 2. MaidRepo（model/maid.py）
| 方法 | 做什麼 | 取代 controller/maid.py 行 |
|---|---|---|
| get(cls, id) | 依 id 讀一筆 | 215 275 278 307 321 327 393 408（outfit_render 70 139） |
| latest_set(player_id) | 玩家最新一組候選 | 37 |
| seed_used(seed) | 這個 seed 已在池裡？ | 45 77 |
| add_maids(rows) | 新女僕寫入並讀回（commit） | 50 51 100 101 103 |
| available(archetype, exclude) | 池裡可發的女僕 | 110 116 |
| open_set(set, maids) | 一組候選＋4 位候選一次寫入 | 163 164 166 168 171 |
| close_set(set, status) | 關掉一組的候選 | 178 180 |
| set_rows(set_id) | 一組的候選與女僕 | 193 213 |
| chosen_ids(player_id) | 玩家已選過的女僕 id | 195 |
| pool(state, limit) | 管理端池子列表 | 244 249 |
| blocked_word(norm) | 名字命中的禁字 | 265 |
| add_player_maid(pm) | 締約（commit，重複回 Clash） | 283 286 288 |
| active(player_id) | 玩家目前的女僕 | 296 |
| outfits_of(pm_id) | 女僕擁有的服裝 | 308 |
| add_trust(pm_id, delta, reason) | 鎖列、改信任、記一筆 | 337 341 342 |
| trust_history(pm_id, limit) | 信任紀錄 | 347 |
| put_outfit(code, vals) / outfit(code) | 服裝建立或修改 / 讀取 | 359-367 / 376 |
| wear(pm_id, outfit_id) | 換穿（先脫再穿，commit） | 383 385 386 411 |
| grant(pm_id, outfit_id, wear) | 給服裝 | 396 400 |
| words() / add_words(items, note) / delete_word(word) | 禁字 | 419 / 429 432 / 437 440 441 |
| player_has_event(player_id, event_id) / player_has_figure(player_id, era_id, code) | 這位玩家已有這位女僕？ | outfit_render 166 / 170 |

## 3. PblRepo（model/pbl.py）
| 方法 | 取代 controller/pbl.py 行 |
|---|---|
| get(cls, id) | 25 42 67 160 189 |
| upsert_kind / upsert_badge / upsert_leaderboard(key, vals) | 35-40 / 111-116 / 191-196 |
| kinds(active_only) / badges() / leaderboards(active_only) | 50 51 / 134 / 209 210 |
| txn_by_idem(player_id, key) | 72 |
| add_txn(t)：鎖玩家列、算餘額、寫入（commit） | 76 79 81 84 88 89 |
| balances(player_id) / recent_txns(player_id) | 95 / 97 |
| badge(key) / badge_in_use(badge_id) / remove(row) | 122 / 139 / 141 142 163 164 219 220 |
| award_badge(...) / player_badges(player_id) | 151 154 / 169 |
| leaderboard(key) / rank(lb, s, e, me) | 202 / 223 245 |
| snapshot(lb, period, key) / save_snapshot(...) | 255 / 272 274 277 |

## 4. EraRepo 加的（model/era.py）
| 方法 | 取代 outfit_render 行 |
|---|---|
| site_by_sid(era_id, sid) | 148 |
| event_by_sid(era_id, sid) | 152 |
| site_in_era(era_id, code) | 160 |
era 用現有 EraRepo.by_code(Era, code)（108），Event 用現有 EraRepo.event_by_no(site_id, no)（161），玩家用 PlayerRepo（111）。

## 5. line_webhook.py
改用現有的 core/database.get_db()（router 都用它），不再 import SessionLocal：
`gen = get_db(); db = next(gen)` … `finally: gen.close()`（跑 get_db 的 finally：db.close()）。
同一個連線池、同樣一條連線，DB 負擔不變。

## 6. 驗證
1. 全部測試在 test DB 跑過。
2. grep controller/*.py：上面的 db.* / select( / insert( / text( 全為 0。
3. 用 dev 網域打 /maids、/outfits、/eras、/players 和 PBL 的端點，回 200，資料跟改之前一樣。
