# 黏著度第 1 期：資料放哪裡（重做，待核准）

依據：`doc/story/story_settings.txt`（每天的服侍對話、主人檔案、劇情寫作原則）與黏著度需求文件。

## 一、放在哪裡的原則

| 資料 | 多久變一次 | 放哪裡 |
|---|---|---|
| 句子庫（叫醒、午餐、抉擇、晚安、亮房） | 很少改 | `backend/data/lines/*.json` → seed 腳本 → 管理 API → Redis |
| 筆記本項目定義（有哪些項目、何時問） | 很少改 | `backend/data/notebook.json` → 同上 |
| 主人的筆記本內容（起床時間、喜歡的茶…） | 每位主人不同，主人可改可刪 | 資料庫：新表 `maid_note` |
| 女僕主動發的訊息（叫醒、中午、抉擇、熬夜） | 送出就成為聊天紀錄 | 資料庫：沿用 `chat_message`，加 3 欄 |
| 待送排程、等 reply 帶出的句子 | 短暫，送完就沒用 | Redis |

不另開 `outbox`：送出的訊息本來就存進 `chat_message`，再開一張表只會重複存同一段文字。

## 二、migration 0010 完整內容

```python
"""Engagement, phase 1: the maid's notebook about her master, and the tags on chat_message that mark her own
messages (wake, lunch, choice, late night) so each goes out once a day and no line repeats within 14 days.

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
        CREATE TABLE game.maid_note (
          id uuid NOT NULL,                                          -- uuid7 from the app
          player_id uuid NOT NULL,                                   -- whose notebook
          item text NOT NULL,                                        -- key in data/notebook.json: wake_time, bed_time, tea ...
          value text NOT NULL,                                       -- what she wrote: '07:00', '烏龍茶', '下週三考試'
          on_date text,                                              -- 'YYYY-MM-DD' for dated items (考試、紀念日); else NULL
          asked_at bigint,                                           -- when she asked how a dated item went (once only)
          source_message_id uuid,                                    -- chat message it came from; NULL = typed in the app
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_maid_note PRIMARY KEY (id),
          CONSTRAINT fk_maid_note_player_id_player FOREIGN KEY (player_id)
            REFERENCES game.player (id) ON DELETE CASCADE,          -- account deleted: notebook goes too
          CONSTRAINT fk_maid_note_source_message_id_chat_message FOREIGN KEY (source_message_id)
            REFERENCES game.chat_message (id) ON DELETE SET NULL,   -- the note outlives the chat line
          CONSTRAINT ck_maid_note_value CHECK (length(btrim(value)) > 0),               -- no empty notes
          CONSTRAINT ck_maid_note_on_date CHECK (on_date IS NULL OR on_date ~ '^\\d{4}-\\d{2}-\\d{2}$')   -- date form
        )
        """
    )
    op.execute("CREATE INDEX ix_maid_note_player_id_item ON game.maid_note (player_id, item)")   # notebook page, wake_time
    op.execute("CREATE INDEX ix_maid_note_on_date ON game.maid_note (on_date) "
               "WHERE on_date IS NOT NULL AND asked_at IS NULL")    # worker: today's exams to cheer, yesterday's to ask
    op.execute("ALTER TABLE game.chat_message ADD COLUMN slot text")          # wake, lunch, choice, late_night; NULL = normal chat
    op.execute("ALTER TABLE game.chat_message ADD COLUMN day text")           # 'YYYY-MM-DD' Taiwan date the slot belongs to
    op.execute("ALTER TABLE game.chat_message ADD COLUMN line_code text")     # line library code used, e.g. wake-m1-01
    op.execute("ALTER TABLE game.chat_message ADD CONSTRAINT ck_chat_message_slot "
               "CHECK (slot IS NULL OR slot IN ('wake', 'lunch', 'choice', 'late_night'))")   # known slots only
    op.execute("CREATE UNIQUE INDEX uq_chat_message_player_id_slot_day ON game.chat_message (player_id, slot, day) "
               "WHERE slot IS NOT NULL")                             # one per slot per day, even if two workers race
    op.execute("CREATE INDEX ix_chat_message_player_id_line_code_at ON game.chat_message (player_id, line_code, at) "
               "WHERE line_code IS NOT NULL")                        # lines used in the last 14 days


def downgrade() -> None:
    op.execute("DROP INDEX game.ix_chat_message_player_id_line_code_at")    # reverse order
    op.execute("DROP INDEX game.uq_chat_message_player_id_slot_day")
    op.execute("ALTER TABLE game.chat_message DROP CONSTRAINT ck_chat_message_slot")
    op.execute("ALTER TABLE game.chat_message DROP COLUMN line_code")
    op.execute("ALTER TABLE game.chat_message DROP COLUMN day")
    op.execute("ALTER TABLE game.chat_message DROP COLUMN slot")
    op.execute("DROP TABLE game.maid_note")                          # notebook last
```

## 三、Redis 裡放什麼（全部可重建，遺失只會少送或晚送，不會重複送）

| key | 內容 | 誰寫、誰讀 |
|---|---|---|
| `lines:{slot}:{archetype}` | 該時段、該人設的句子 JSON 陣列 | 管理 API 寫；挑句子時讀 |
| `notebook:items` | 筆記本項目定義 | 管理 API 寫；女僕問問題、App 筆記本頁讀 |
| `held:{player_id}` | reply 送法的句子，等主人下次開口 | worker 寫；webhook 回覆時取出 |

同一天不重複、14 天不重複，都查 `chat_message`（上面兩個索引），不靠 Redis，所以 Redis 清空也不會重複送。
