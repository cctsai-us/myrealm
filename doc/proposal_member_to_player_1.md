# member → player：檔案 1／共 13：`backend/migrations/versions/0012_member_to_player.py`（新增）

```python
"""member merged into player (owner 2026-11-24 "CHANGE TO PLAYER"): game.member's columns move onto game.player
(rows copied), game.member is dropped, game.member_consent becomes game.player_consent. game.player_event stays.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-24
"""
from typing import Sequence, Union                                   # alembic header types

from alembic import op                                               # raw SQL, as 0001-0011

revision: str = "0012"                                               # this migration
down_revision: Union[str, None] = "0011"                             # after the Facebook id
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

RENAMES = [                                                          # member_consent names -> player_consent names
    ("CONSTRAINT", "pk_member_consent", "pk_player_consent"),        # primary key
    ("CONSTRAINT", "fk_member_consent_player_id_player", "fk_player_consent_player_id_player"),   # player FK
    ("CONSTRAINT", "ck_member_consent_kind", "ck_player_consent_kind"),           # kind length check
    ("CONSTRAINT", "ck_member_consent_version", "ck_player_consent_version"),     # version length check
    ("INDEX", "ix_member_consent_player_id_kind_at", "ix_player_consent_player_id_kind_at"),   # lookup index
]
COLUMNS = "status, joined_at, last_active_at, locale, notify_push, quiet_from_min, quiet_to_min"   # what moves


def _rename(old_to_new: bool) -> None:
    """Rename every constraint and index in RENAMES, forward (member -> player) or back."""
    table = "game.player_consent" if old_to_new else "game.member_consent"   # the table's name at this moment
    for what, member_name, player_name in RENAMES:                   # one name at a time
        a, b = (member_name, player_name) if old_to_new else (player_name, member_name)   # from, to
        if what == "INDEX":                                          # indexes are renamed on their own
            op.execute(f"ALTER INDEX game.{a} RENAME TO {b}")        # e.g. ix_member_... -> ix_player_...
        else:                                                        # constraints through their table
            op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {a} TO {b}")


def upgrade() -> None:
    op.execute("ALTER TABLE game.player ADD COLUMN status text NOT NULL DEFAULT 'active'")         # active/suspended/left
    op.execute("ALTER TABLE game.player ADD COLUMN joined_at bigint NOT NULL DEFAULT sys.now_ms()")   # unix ms
    op.execute("ALTER TABLE game.player ADD COLUMN last_active_at bigint")                         # last login, unix ms
    op.execute("ALTER TABLE game.player ADD COLUMN locale text NOT NULL DEFAULT 'zh-TW'")          # BCP 47 tag
    op.execute("ALTER TABLE game.player ADD COLUMN notify_push boolean NOT NULL DEFAULT true")     # maid may push
    op.execute("ALTER TABLE game.player ADD COLUMN quiet_from_min smallint")                       # quiet hours start
    op.execute("ALTER TABLE game.player ADD COLUMN quiet_to_min smallint")                         # quiet hours end
    op.execute("ALTER TABLE game.player ADD CONSTRAINT ck_player_status "
               "CHECK (status IN ('active', 'suspended', 'left'))")  # same values as member had
    op.execute("ALTER TABLE game.player ADD CONSTRAINT ck_player_locale "
               "CHECK (locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$')")   # e.g. zh-TW, en, ja
    op.execute("ALTER TABLE game.player ADD CONSTRAINT ck_player_quiet_from_min "
               "CHECK (quiet_from_min BETWEEN 0 AND 1439)")          # minute of the day
    op.execute("ALTER TABLE game.player ADD CONSTRAINT ck_player_quiet_to_min "
               "CHECK (quiet_to_min BETWEEN 0 AND 1439)")            # minute of the day
    op.execute(f"UPDATE game.player p SET ({COLUMNS}) = "
               f"(SELECT {COLUMNS} FROM game.member m WHERE m.player_id = p.id) "
               "WHERE EXISTS (SELECT 1 FROM game.member m WHERE m.player_id = p.id)")   # copy each member row over
    op.execute("DROP TABLE game.member")                             # its data now lives on game.player
    op.execute("ALTER TABLE game.member_consent RENAME TO player_consent")   # same rows, new name
    _rename(True)                                                    # its constraints and index too


def downgrade() -> None:
    _rename(False)                                                   # names back first (table still player_consent)
    op.execute("ALTER TABLE game.player_consent RENAME TO member_consent")   # table name back
    op.execute("CREATE TABLE game.member ("                          # 0003's table
               "player_id uuid NOT NULL, "                           # one row per player
               "status text NOT NULL DEFAULT 'active', "             # active/suspended/left
               "joined_at bigint NOT NULL DEFAULT sys.now_ms(), "    # unix ms
               "last_active_at bigint, "                             # last login
               "locale text NOT NULL DEFAULT 'zh-TW', "              # BCP 47
               "notify_push boolean NOT NULL DEFAULT true, "         # maid may push
               "quiet_from_min smallint, "                           # quiet hours start
               "quiet_to_min smallint, "                             # quiet hours end
               "created_at bigint NOT NULL DEFAULT sys.now_ms(), "   # audit
               "updated_at bigint NOT NULL DEFAULT sys.now_ms(), "   # audit
               "CONSTRAINT pk_member PRIMARY KEY (player_id), "      # 0003's names
               "CONSTRAINT fk_member_player_id_player FOREIGN KEY (player_id) "
               "REFERENCES game.player (id) ON DELETE CASCADE, "     # deleted with the player
               "CONSTRAINT ck_member_status CHECK (status IN ('active', 'suspended', 'left')), "   # same values
               "CONSTRAINT ck_member_locale CHECK (locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'), "   # same format
               "CONSTRAINT ck_member_quiet_from_min CHECK (quiet_from_min BETWEEN 0 AND 1439), "   # minute of day
               "CONSTRAINT ck_member_quiet_to_min CHECK (quiet_to_min BETWEEN 0 AND 1439))")       # minute of day
    op.execute(f"INSERT INTO game.member (player_id, {COLUMNS}) SELECT id, {COLUMNS} FROM game.player")   # refill
    for c in ("ck_player_quiet_to_min", "ck_player_quiet_from_min", "ck_player_locale", "ck_player_status"):
        op.execute(f"ALTER TABLE game.player DROP CONSTRAINT {c}")    # checks off player
    for c in ("quiet_to_min", "quiet_from_min", "notify_push", "locale", "last_active_at", "joined_at", "status"):
        op.execute(f"ALTER TABLE game.player DROP COLUMN {c}")        # columns off player: back to 0011
```

驗證（核准後）：拋棄式資料庫 upgrade → 建一位有 member 資料的玩家先跑到 0011 再升 0012，讀回欄位一致 →
downgrade → 讀回 member 一致 → 刪庫。
