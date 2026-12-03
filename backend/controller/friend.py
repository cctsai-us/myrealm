"""遊戲內好友 (owner 12-02): ask by player id (met in the game: raid result, alerts) or by 好友碼; the other
accepts or declines; either side removes. Asking someone who already asked me = yes. NPC players (they never answer):
friend_rules.npc true = asking one makes us friends at once (owner 12-02: allowed for now), false = cannot be asked.
Limits: setting friend_rules {max, pending_max}; a missing number = no limit. Never LINE friends."""
from __future__ import annotations                                   # type hints as text

import secrets                                                       # random codes
import string                                                        # their letters
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import live, player, setting                         # hints, names, friend_rules
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # unix ms
from model.friend import Friend, FriendRepo                          # Repo only; no sqlalchemy here
from model.player import Player, PlayerRepo                          # code lookup

CODE_LEN = 12                                                        # owner 11-28: ids are 12 random letters A-Za-z


def code(db, p: Player) -> str:
    """My 好友碼; made and kept the first time it is needed."""
    if p.friend_code:
        return p.friend_code
    r = PlayerRepo(db)
    for _ in range(20):                                              # 52^12 codes: a clash is near impossible
        c = "".join(secrets.choice(string.ascii_letters) for _ in range(CODE_LEN))
        if r.by_code(c) is None:
            r.set_friend_code(p, c)
            return c
    raise AppError(500, "friend.code", "好友碼產生失敗")


def ids(db, p: Player) -> set[uuid.UUID]:
    """My friends' player ids."""
    return {f.friend_id if f.player_id == p.id else f.player_id for f in FriendRepo(db).friends_of(p.id)}


def page(db, p: Player) -> dict:
    """好友頁: asks waiting for me, my friends, the ids I asked, my code, the limit."""
    r = FriendRepo(db)
    name = lambda pid: player.nickname(db, player.get(db, pid))      # noqa: E731
    return {"code": code(db, p),
            "incoming": [{"id": str(f.id), "player": str(f.player_id), "name": name(f.player_id), "at": f.created_at} for f in r.incoming(p.id)],
            "friends": [_one(db, p, f) for f in r.friends_of(p.id)],
            "outgoing": [str(f.friend_id) for f in r.outgoing(p.id)],   # ＋好友 shows 已邀請 for these
            "max": (setting.get(db, "friend_rules", None) or {}).get("max")}


def _one(db, p: Player, f: Friend) -> dict:                          # one friend as the page shows it
    other = player.get(db, f.friend_id if f.player_id == p.id else f.player_id)
    return {"id": str(f.id), "player": str(other.id), "name": player.nickname(db, other),
            "last_seen_at": other.last_seen_at}                 # owner 12-02: nothing about raids (the game picks, the cooldown stays hidden)


def request(db, p: Player, player_id: str | None, code_: str | None) -> dict:
    """＋好友 / 好友碼: a new ask; already asked = nothing new; they asked me first = friends now."""
    rules = setting.get(db, "friend_rules", None) or {}
    r, other = FriendRepo(db), _target(db, p, player_id, code_, bool(rules.get("npc")))
    f = r.pair(p.id, other.id)
    if f and f.status == "accepted":
        raise AppError(409, "friend.already", "已經是好友")
    if f and f.friend_id == p.id:                                    # they asked me: asking back is a yes
        return accept(db, p, f.id)
    if f:
        return {"status": "pending"}                                 # my ask is still waiting
    if other.kind == "npc":                                          # an NPC says yes at once (friend_rules.npc); only my list must have room
        _room(r, rules, p.id)
        now = now_ms()
        r.add(Friend(id=uuid7(), player_id=p.id, friend_id=other.id, status="accepted", created_at=now, accepted_at=now))
        r.commit()
        return {"status": "accepted"}
    if rules.get("pending_max") is not None and r.count_outgoing(p.id) >= rules["pending_max"]:
        raise AppError(409, "friend.pending_full", "送出的邀請太多了")
    _room(r, rules, p.id)                                            # my list is not full
    r.add(Friend(id=uuid7(), player_id=p.id, friend_id=other.id, status="pending", created_at=now_ms()))
    r.commit()
    live.to_player(other.id, "friends")                              # 某某想加你為好友 (their alert row, friends page)
    return {"status": "pending"}


def accept(db, p: Player, row_id: uuid.UUID) -> dict:
    """接受: only the one who was asked; both lists must have room."""
    r = FriendRepo(db)
    f = r.get(row_id)
    if f is None or f.friend_id != p.id or f.status != "pending":
        raise AppError(404, "friend.none", "找不到這個邀請")
    rules = setting.get(db, "friend_rules", None) or {}
    _room(r, rules, p.id)                                            # mine
    _room(r, rules, f.player_id, "friend.their_full", "對方的好友已滿")   # theirs
    f.status, f.accepted_at = "accepted", now_ms()
    r.commit()
    live.to_player(f.player_id, "friends")                           # the asker sees the new friend
    return {"status": "accepted"}


def decline(db, p: Player, row_id: uuid.UUID) -> dict:
    """拒絕: the ask is gone; the asker is not told."""
    r = FriendRepo(db)
    f = r.get(row_id)
    if f is None or f.friend_id != p.id or f.status != "pending":
        raise AppError(404, "friend.none", "找不到這個邀請")
    r.delete(f)
    r.commit()
    return {"status": "declined"}


def remove(db, p: Player, row_id: uuid.UUID) -> dict:
    """刪除好友 (or take back my own ask): the row goes, so both sides lose it."""
    r = FriendRepo(db)
    f = r.get(row_id)
    if f is None or p.id not in (f.player_id, f.friend_id):
        raise AppError(404, "friend.none", "找不到這位好友")
    other = f.friend_id if f.player_id == p.id else f.player_id      # the other side
    r.delete(f)
    r.commit()
    live.to_player(other, "friends")                                 # gone from their list too
    return {"status": "removed"}


def incoming_alerts(db, p: Player, limit: int) -> list[dict]:
    """The slot's alerts: someone wants to be my friend."""
    return [{"at": f.created_at, "kind": "friend_request", "player": str(f.player_id),
             "name": player.nickname(db, player.get(db, f.player_id))} for f in FriendRepo(db).incoming(p.id, limit)]


def _room(r: FriendRepo, rules: dict, pid: uuid.UUID, err: str = "friend.full", msg: str = "好友已滿") -> None:
    if rules.get("max") is not None and r.count_friends(pid) >= rules["max"]:
        raise AppError(409, err, msg)


def _target(db, p: Player, player_id: str | None, code_: str | None, npc: bool) -> Player:
    """The player asked: by code, else by id; never myself; an NPC only when friend_rules.npc; only active players."""
    if code_:
        o = PlayerRepo(db).by_code(code_.strip())
        if o is None:
            raise AppError(404, "friend.no_code", "找不到這個好友碼")
    elif player_id:
        try:
            o = PlayerRepo(db).get(uuid.UUID(player_id))
        except ValueError:
            o = None                                                 # not an id
        if o is None:
            raise AppError(404, "friend.no_player", "找不到這位玩家")
    else:
        raise AppError(400, "friend.who", "請帶 player 或 code")
    if o.id == p.id:
        raise AppError(400, "friend.self", "不能加自己")
    if (o.kind == "npc" and not npc) or o.status != "active":
        raise AppError(404, "friend.no_player", "找不到這位玩家")
    return o
