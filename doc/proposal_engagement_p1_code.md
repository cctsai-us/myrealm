# 黏著度第 1 期：完整程式碼（一次一個檔案，老闆核准一個才給下一個）

已決定（2026-11-24）：
- 送法 B，可以切成 A 或 C；
- 記憶規則、關係 6 階照需求文件的值；
- 5 張新表；
- 核准後由我寫入並執行。
- 句子庫不放資料表：JSON 放在 `backend/data/lines/`，透過 API 載入 Redis，也透過 API 讀取。

---

## 檔案清單（修訂版，待核准）

```
backend/
├── migrations/versions/0010_engage.py   [新增] player_schedule、outbox（line_code text）、maid_memory
├── core/redis/__init__.py               [新增] get_redis()，照 yoii
├── data/lines/{wake,lunch,choice,night}.json   [新增] 句子庫（由 xlsx 轉出）
├── data/lines/room_unlock.json          [新增] 亮房台詞，同樣經 API 載入 Redis
├── model/engage.py                      [新增] 3 張表的 ORM 與 Repo
├── model/lines.py                       [新增] 句子的 pydantic 格式（LineIn、PickIn、PickOut）
├── controller/lines.py                  [新增] 檢查後寫入 Redis；挑句子
├── router/lines.py                      [新增] PUT /admin/lines/{slot}、POST /admin/lines/pick
├── controller/engage.py                 [新增] 排進 outbox、送出、reply 時帶出
├── controller/memory.py                 [新增] 記憶：寫入、提起、過期
├── controller/maid_chat.py              [修改] 回覆前帶出 outbox；記下記憶
├── controller/maid.py                   [修改] 關係升階
├── controller/mansion.py                [修改] 燈到門檻就亮房
├── provider/line_messaging.py           [修改] 新增 push、快速回覆
├── router/engage.py                     [新增] 玩家設定叫醒時間、午餐開關
├── worker/engage.py                     [新增] 每輪排程與送出；呼叫 /admin/lines/pick
├── main.py                              [修改] 掛上 lines、engage 兩個 router
├── requirements.txt                     [修改] 加 redis
└── tests/test_lines.py、test_engage.py、test_memory.py   [新增]
script/
├── seed_lines.py                        [新增] 讀 data/lines/*.json → PUT /admin/lines/{slot}
└── seed/engage.json                     [新增] 送法、間隔、上限等 setting
```

運作步驟（核准後由我執行）：跑 migration 0010 → 重開 myrealm-api → 跑 seed_lines.py、seed engage 設定 → 新增並啟動 myrealm-engage-worker → 驗證。

---

## 檔案 1／共 12：`backend/migrations/versions/0010_engage.py`（新增）

建立 5 張表。所有數字（叫醒預設時間、上限、門檻）都不寫在這裡，之後透過管理 API 存進 `setting`。

```python
"""Engagement, phase 1: each player's schedule, the line library, the outbox of the maid's own messages (push or held
for the next reply), the maid's memories of what the player said, and what she says when a room lights up.
Numbers (default wake time, caps, thresholds) are settings seeded through the admin API, not constants here.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-24
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0009

revision: str = "0010"                                               # this migration
down_revision: Union[str, None] = "0009"                             # after the maid pool
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.player_schedule (
          player_id uuid NOT NULL,                                   -- one row per player
          wake_time text,                                            -- 'HH:MM' local; NULL = setting engage_wake_default
          lunch_on boolean NOT NULL DEFAULT true,                    -- the player may turn the lunch message off
          tz text NOT NULL DEFAULT 'Asia/Taipei',                    -- IANA zone the times are in
          city text,                                                 -- 縣市 only (weather, local info); never an address
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_player_schedule PRIMARY KEY (player_id),
          CONSTRAINT fk_player_schedule_player_id_player FOREIGN KEY (player_id)
            REFERENCES game.player (id) ON DELETE CASCADE,          -- account deleted: schedule goes too
          CONSTRAINT ck_player_schedule_wake_time
            CHECK (wake_time IS NULL OR wake_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$')   -- 00:00-23:59
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.line_template (
          id uuid NOT NULL,                                          -- uuid7 from the app
          code text NOT NULL,                                        -- sheet 編號, e.g. wake-m1-01; import matches on it
          slot text NOT NULL,                                        -- sheet 時段: wake, lunch, choice, night, emergency
          archetype text NOT NULL,                                   -- sheet 女僕 = persona: 一..四 -> cand1..cand4
          cond text NOT NULL DEFAULT '通用',                          -- sheet 條件, as written (通用, 週一, 下雨 ...)
          text text NOT NULL,                                        -- sheet 句子; {主人}/{時間} filled at send
          voice_note text,                                           -- sheet 語氣情緒（配音用）
          emoji text,                                                -- sheet Emoji
          review text,                                               -- sheet 狀態: NULL (not reviewed), OK, 改, 刪
          review_note text,                                          -- sheet 修改意見
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_line_template PRIMARY KEY (id),
          CONSTRAINT uq_line_template_code UNIQUE (code),            -- one row per sheet line
          CONSTRAINT ck_line_template_slot CHECK (slot IN ('wake', 'lunch', 'choice', 'night', 'emergency')),
          CONSTRAINT ck_line_template_review CHECK (review IS NULL OR review IN ('OK', '改', '刪')),
          CONSTRAINT ck_line_template_text CHECK (length(btrim(text)) > 0)   -- no empty lines
        )
        """
    )
    op.execute("CREATE INDEX ix_line_template_slot_archetype ON game.line_template (slot, archetype) "
               "WHERE review = 'OK'")                                # OPEN: picker uses only OK lines? (owner decides)
    op.execute(
        """
        CREATE TABLE game.outbox (
          id uuid NOT NULL,                                          -- uuid7 from the app
          player_id uuid NOT NULL,                                   -- to whom
          slot text NOT NULL,                                        -- same slots as line_template
          day text NOT NULL,                                         -- 'YYYY-MM-DD' in the player's zone (daily cap)
          due_at bigint NOT NULL,                                    -- unix ms it should go out
          delivery text NOT NULL,                                    -- push (paid) or reply (held for the next reply)
          status text NOT NULL DEFAULT 'pending',                    -- see the check below
          template_id uuid,                                          -- the library line used (14-day no-repeat)
          text text,                                                 -- the final message, set when composed
          buttons jsonb,                                             -- quick-reply buttons, if any
          attempts smallint NOT NULL DEFAULT 0,                      -- push tries so far
          error text,                                                -- last failure (exception type only)
          sent_at bigint,                                            -- when pushed, logged or folded into a reply
          chat_message_id uuid,                                      -- the stored chat_message it became
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_outbox PRIMARY KEY (id),
          CONSTRAINT fk_outbox_player_id_player FOREIGN KEY (player_id)
            REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_outbox_template_id_line_template FOREIGN KEY (template_id)
            REFERENCES game.line_template (id) ON DELETE SET NULL,   -- a deleted line keeps the history row
          CONSTRAINT fk_outbox_chat_message_id_chat_message FOREIGN KEY (chat_message_id)
            REFERENCES game.chat_message (id) ON DELETE SET NULL,
          CONSTRAINT uq_outbox_player_id_slot_day UNIQUE (player_id, slot, day),   -- one per slot per day; workers race safely
          CONSTRAINT ck_outbox_slot CHECK (slot IN ('wake', 'lunch', 'choice', 'night', 'emergency')),
          CONSTRAINT ck_outbox_delivery CHECK (delivery IN ('push', 'reply')),
          CONSTRAINT ck_outbox_status CHECK (status IN (
            'pending',                                               -- waiting for due_at (push) or the next reply
            'sent',                                                  -- pushed to LINE
            'dry_run',                                               -- push composed and stored, not sent (dry_run on)
            'replied',                                               -- folded into a free reply
            'skipped',                                               -- daily cap, quiet hours or slot turned off
            'expired',                                               -- reply-held line no longer relevant (next day)
            'failed'))                                               -- push failed after all tries
        )
        """
    )
    op.execute("CREATE INDEX ix_outbox_status_due_at ON game.outbox (status, due_at)")   # the worker's queue scan
    op.execute("CREATE INDEX ix_outbox_player_id_day ON game.outbox (player_id, day)")   # daily cap, held lines
    op.execute("CREATE INDEX ix_outbox_player_id_template_id_sent_at ON game.outbox (player_id, template_id, sent_at)")  # no-repeat
    op.execute(
        """
        CREATE TABLE game.maid_memory (
          id uuid NOT NULL,                                          -- uuid7 from the app
          player_id uuid NOT NULL,                                   -- whose maid remembers
          kind text NOT NULL,                                        -- plan (考試), state (感冒), like (喜歡咖啡)
          content text NOT NULL,                                     -- short sentence in the maid's notes
          ask_on text,                                               -- 'YYYY-MM-DD' to bring it up; NULL for likes
          asked_at bigint,                                           -- when she brought it up (then expiry starts)
          last_used_at bigint,                                       -- likes: least recently used is dropped first
          source_message_id uuid,                                    -- the player's message it came from
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid_memory PRIMARY KEY (id),
          CONSTRAINT fk_maid_memory_player_id_player FOREIGN KEY (player_id)
            REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT fk_maid_memory_source_message_id_chat_message FOREIGN KEY (source_message_id)
            REFERENCES game.chat_message (id) ON DELETE SET NULL,
          CONSTRAINT ck_maid_memory_kind CHECK (kind IN ('plan', 'state', 'like')),
          CONSTRAINT ck_maid_memory_content CHECK (length(btrim(content)) > 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_memory_player_id_ask_on ON game.maid_memory (player_id, ask_on) "
               "WHERE asked_at IS NULL")                             # what to bring up today
    op.execute("CREATE INDEX ix_maid_memory_player_id_kind ON game.maid_memory (player_id, kind)")   # caps per kind
    op.execute(
        """
        CREATE TABLE game.room_unlock_line (
          id uuid NOT NULL,                                          -- uuid7 from the app
          room text NOT NULL,                                        -- mansion room id (kitchen, library ...)
          archetype text,                                            -- maid archetype; NULL = any maid
          text text NOT NULL,                                        -- what she says in LINE when it lights up
          story jsonb NOT NULL DEFAULT '[]'::jsonb,                  -- the room's short story (lines for the app)
          active boolean NOT NULL DEFAULT true,
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_room_unlock_line PRIMARY KEY (id),
          CONSTRAINT ck_room_unlock_line_text CHECK (length(btrim(text)) > 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_room_unlock_line_room ON game.room_unlock_line (room) WHERE active")   # lookup by room


def downgrade() -> None:
    op.execute("DROP TABLE game.room_unlock_line")                   # reverse order of creation
    op.execute("DROP TABLE game.maid_memory")
    op.execute("DROP TABLE game.outbox")                             # before line_template (its FK)
    op.execute("DROP TABLE game.line_template")
    op.execute("DROP TABLE game.player_schedule")
```

### 為什麼這樣設計
- `outbox` 的 `(player_id, slot, day)` 是唯一的：同一位主人、同一時段、同一天只會有一則。就算 worker 重跑或兩個同時跑，也不會重複送。
- `outbox.delivery` 在排進去的當下，依 `engage_delivery` 設定寫入。之後切換 A／B／C，只影響之後新排的訊息。
- 14 天不重複：直接查 `outbox`，看最近 14 天這位主人用過哪些 `template_id`，不另外開表。
- 記憶只存一句短的內容和類型。敏感資料在寫進資料庫之前就由程式擋掉（檔案 4）。
- `player_schedule.city` 只存縣市，不存地址或座標。

### 之後的 11 個檔案（依序，每個都等核准）
2. `model/engage.py`
3. `controller/engage.py`
4. `controller/memory.py`
5. `controller/maid_chat.py`（修改）
6. `controller/maid.py`（修改：升階）
7. `controller/mansion.py`（修改：燈到門檻就亮房）
8. `provider/line_messaging.py`（修改：push、快速回覆）
9. `router/engage.py`
10. `worker/engage.py`
11. `tests/test_engage.py`、`tests/test_memory.py`
12. `script/seed/engage.json`
