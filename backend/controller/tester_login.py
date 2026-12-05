"""Tester login codes (owner 12-03): the test browser signs in as a tester without LINE. Only where the env sets
TESTER_LOGIN=1 (dev / qa); prod never sets it. A code works for setting tester_login_minutes and only while the
player is still ticked as a tester. The game is the same: the test browser's liff.getIDToken() returns the code."""
import os                                                            # TESTER_LOGIN from envs/.env.<env>
import secrets                                                       # unguessable codes
import uuid                                                          # player ids

from controller import line_auth, player, setting                    # 401 type, the tester tick, the code's life
from core.redis import get_redis                                     # codes live here and expire by themselves
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # unix ms

PREFIX, KEY = "tst_", "tester_login:{}"                              # a code looks like tst_xxx; Redis key -> player id


def enabled() -> bool:
    return os.environ.get("TESTER_LOGIN") == "1"                     # dev / qa envs only; prod never sets it


def issue(db, player_id: uuid.UUID) -> dict:
    """Admin: a short code for this tester."""
    if not enabled():
        raise AppError(404, "tester_login.off", "這個環境沒有開測試員登入")
    if not player.tester_since(db, player_id):
        raise AppError(409, "tester_login.not_tester", "這位玩家不是測試員")
    mins = float(setting.get(db, "tester_login_minutes"))            # how long a code works (admin setting)
    code = PREFIX + secrets.token_urlsafe(24)                        # unguessable
    get_redis().set(KEY.format(code), str(player_id), ex=int(mins * 60))   # gone by itself when it expires
    return {"code": code, "expires_at": now_ms() + int(mins * 60_000)}


def player_of(db, code: str):
    """The login: the tester this code was issued for, or NotSignedIn (off, unknown, expired, no longer a tester)."""
    pid = get_redis().get(KEY.format(code)) if enabled() else None   # None when off or expired
    if not pid or not player.tester_since(db, uuid.UUID(pid)):
        raise line_auth.NotSignedIn("測試登入碼無效或過期")
    p = player.get(db, uuid.UUID(pid))                               # still a tester, code not expired
    from controller import maid_life                                 # here: maid_life imports controllers that use this one
    maid_life.first_grant(db, p)                                     # owner 12-04: a tester's first login too
    return p
