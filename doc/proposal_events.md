# 提案：記錄玩家登入與行為（2026-11-22，等老闆說「可以」才動手）

老闆：「LOG USERS' LOGIN AND BEHAVIOR」。同時修第一次登入的 500（兩個請求同時新增同一位玩家）。

## 1. 資料表 `game.player_event`（migration 0002）
```sql
CREATE TABLE game.player_event (
  id uuid PRIMARY KEY,                                  -- uuid7 from the app (time-ordered)
  player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,
  kind text NOT NULL CHECK (length(kind) BETWEEN 1 AND 64),   -- e.g. login, page_view, tap (free text, not a fixed list)
  at bigint NOT NULL DEFAULT sys.now_ms(),              -- unix ms
  detail jsonb NOT NULL DEFAULT '{}'::jsonb             -- small facts about the event (see rules below)
);
CREATE INDEX ix_player_event_player_id_at ON game.player_event (player_id, at);
CREATE INDEX ix_player_event_kind_at ON game.player_event (kind, at);
```
規則（CLAUDE.md）：不存身分證、地址、電話、收入、健康、宗教、政治；不存 IP；`detail` 上限 4 KB。

## 2. 登入事件（後端自動記，不靠前端）
`dependency/line.py` 的 `current_player`：同一個 LINE token 第一次被驗證時記一筆 `login`
（同一個 token 10 分鐘內重複呼叫不重記）：
```python
detail = {"line_name": name,                            # the name LINE returned (answers the "both cctsai" question)
          "sub_tail": sub[-4:],                         # last 4 chars of the LINE user id, to tell accounts apart
          "os": ctx.get("os"), "lang": ctx.get("lang"), # from the page (liff.getOS / getLanguage), optional
          "in_client": ctx.get("in_client"), "line_ver": ctx.get("line_ver")}
```
`os`、`lang`、`in_client`、`line_ver` 由前端在 `X-Client` header 帶來（JSON，可省略）。

## 3. 行為事件（前端送）
- `POST /api/v1/events`，body `{"events": [{"kind": "page_view", "detail": {"path": "/zh-TW"}}, ...]}`，一次最多 50 筆。
- 前端 `src/lib/track.ts`：`track(kind, detail)` 先放進佇列，每 5 秒或頁面隱藏時一次送出（`navigator.sendBeacon` 不能帶
  Authorization，所以用 `fetch(..., {keepalive: true})`）。
- P0 先記：`page_view`（每次換頁）、`app_open`（MINI App 打開）、`app_hide`（切到背景，附停留秒數）。
  之後每個新功能自己加 `track(...)`。

## 4. 修 500：建立玩家改成一個 SQL 完成
```python
stmt = insert(Player).values(id=uuid7(), line_user_id=line_user_id, display_name=name, last_seen_at=now)
stmt = stmt.on_conflict_do_update(index_elements=[Player.line_user_id],
                                  set_={"last_seen_at": now, "updated_at": now, **({"display_name": name} if name else {})})
pid = db.execute(stmt.returning(Player.id)).scalar_one()   # race-free: concurrent first sign-ins all get 200
```

## 5. 查看
- 先用 SQL（我幫老闆查）：每人登入次數、最後登入、每天活躍人數、各頁面瀏覽數。
- 之後做管理頁（另提案）。

## 6. 測試
- 同時 5 個 `/me`：全部 200、只有 1 位玩家、只有 1 筆 `login`。
- `POST /events`：未登入 401、超過 50 筆 400、detail 超過 4 KB 400、正常寫入後從 DB 讀回。
- 真機：兩支手機各開一次，從 DB 讀回兩筆 `login`，比對 `line_name` 與 `sub_tail`。
