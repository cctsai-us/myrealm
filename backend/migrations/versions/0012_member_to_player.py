"""member merged into player: game.member's columns move onto game.player (rows copied), game.member dropped,
game.member_consent renamed game.player_consent. game.player_event stays.
Revision ID: 0012 / Revises: 0011 / Create Date: 2026-11-24"""
from typing import Sequence, Union                                   # alembic header types
from alembic import op                                               # raw SQL, as 0001-0011

revision: str = "0012"                                               # this migration
down_revision: Union[str, None] = "0011"                             # after the Facebook id
branch_labels: Union[str, Sequence[str], None] = None                # no branches
depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps

RENAMES = [("CONSTRAINT", "pk_member_consent", "pk_player_consent"),                       # primary key
           ("CONSTRAINT", "fk_member_consent_player_id_player", "fk_player_consent_player_id_player"),   # player FK
           ("CONSTRAINT", "ck_member_consent_kind", "ck_player_consent_kind"),             # kind length check
           ("CONSTRAINT", "ck_member_consent_version", "ck_player_consent_version"),       # version length check
           ("INDEX", "ix_member_consent_player_id_kind_at", "ix_player_consent_player_id_kind_at")]   # lookup index
COLUMNS = "status, joined_at, last_active_at, locale, notify_push, quiet_from_min, quiet_to_min"   # what moves
CHECKS = {"ck_player_status": "status IN ('active', 'suspended', 'left')",                 # same values as member
          "ck_player_locale": "locale ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'",              # zh-TW, en, ja ...
          "ck_player_quiet_from_min": "quiet_from_min BETWEEN 0 AND 1439",                # minute of the day
          "ck_player_quiet_to_min": "quiet_to_min BETWEEN 0 AND 1439"}                    # minute of the day
ADD = ["status text NOT NULL DEFAULT 'active'", "joined_at bigint NOT NULL DEFAULT sys.now_ms()",   # state, joined
       "last_active_at bigint", "locale text NOT NULL DEFAULT 'zh-TW'",                              # last login, lang
       "notify_push boolean NOT NULL DEFAULT true", "quiet_from_min smallint", "quiet_to_min smallint"]   # prefs


def _rename(forward: bool) -> None:
    table = "game.player_consent"                                     # both ways: renamed while it has this name
    for what, old, new in RENAMES:                                   # one name at a time
        a, b = (old, new) if forward else (new, old)                 # from, to
        op.execute(f"ALTER INDEX game.{a} RENAME TO {b}" if what == "INDEX"           # index on its own
                   else f"ALTER TABLE {table} RENAME CONSTRAINT {a} TO {b}")          # constraint via its table


def upgrade() -> None:
    for col in ADD:                                                  # the member columns onto player
        op.execute(f"ALTER TABLE game.player ADD COLUMN {col}")
    for name, rule in CHECKS.items():                                # and their checks
        op.execute(f"ALTER TABLE game.player ADD CONSTRAINT {name} CHECK ({rule})")
    op.execute(f"UPDATE game.player p SET ({COLUMNS}) = (SELECT {COLUMNS} FROM game.member m WHERE m.player_id = p.id) "
               "WHERE EXISTS (SELECT 1 FROM game.member m WHERE m.player_id = p.id)")   # copy each member row over
    op.execute("DROP TABLE game.member")                             # its data now lives on player
    op.execute("ALTER TABLE game.member_consent RENAME TO player_consent")   # same rows, new name
    _rename(True)                                                    # its constraints and index too


def downgrade() -> None:
    _rename(False)                                                   # names back first
    op.execute("ALTER TABLE game.player_consent RENAME TO member_consent")   # table name back
    op.execute("CREATE TABLE game.member (player_id uuid NOT NULL, " + ", ".join(ADD) +       # 0003's columns
               ", created_at bigint NOT NULL DEFAULT sys.now_ms(), updated_at bigint NOT NULL DEFAULT sys.now_ms(), "
               "CONSTRAINT pk_member PRIMARY KEY (player_id), CONSTRAINT fk_member_player_id_player FOREIGN KEY "
               "(player_id) REFERENCES game.player (id) ON DELETE CASCADE, " +                # 0003's names
               ", ".join(f"CONSTRAINT {n.replace('player', 'member', 1)} CHECK ({r})" for n, r in CHECKS.items()) + ")")
    op.execute(f"INSERT INTO game.member (player_id, {COLUMNS}) SELECT id, {COLUMNS} FROM game.player")   # refill
    for name in CHECKS:                                              # checks off player
        op.execute(f"ALTER TABLE game.player DROP CONSTRAINT {name}")
    for col in ADD:                                                  # columns off player: back to 0011
        op.execute(f"ALTER TABLE game.player DROP COLUMN {col.split()[0]}")
