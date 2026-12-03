"""即時推播 (owner 12-02): one WebSocket per open game (each player their own line) carries player and game updates.
to_player() / to_all() send a short hint {kind, data}; the page reads the real data again through the API (never data
in the push). One Redis channel for all API workers (owner 12-02: per-player channels later, if the load needs it).
Sign-in: POST /player/live/ticket (LINE token checked as on every call) gives a one-time ticket (60 s) that opens the
socket, so no token is in a URL and the socket holds no DB session. Limits: setting live_rules (admin) —
max_sockets per player (oldest closed), tickets_per_min, max_msg_bytes, origins (the game's own sites only)."""
import asyncio                                                       # the per-worker listener task
import json                                                          # tickets and outgoing text
import secrets                                                       # tickets, socket ids

from fastapi import WebSocket, WebSocketDisconnect                   # the socket type, its close

from controller import setting                                       # live_rules
from core.redis import get_redis                                     # tickets, rate limit, who has which sockets
from core.redis.live import listen, publish                          # the shared channel
from helper.errors import AppError                                   # 403 / 429
from helper.time import now_ms                                       # socket order (oldest first)

TICKET_TTL = 60                                                      # seconds a ticket may wait to be used
K_TICKET, K_RATE, K_SOCKS = "myrealm:live:ticket:", "myrealm:live:rate:", "myrealm:live:socks:"   # Redis keys (+ ticket / player id)
CLOSE = "_close"                                                     # internal kind: close these sockets (never sent to a page)
_socks: dict[str, dict[str, WebSocket]] = {}                         # player id -> {socket id: socket} on this worker
_task: asyncio.Task | None = None                                    # this worker's listener


def to_player(player_id, kind: str, data: dict | None = None) -> None:
    """A hint to one player's open games (any worker), e.g. to_player(b.id, "friends")."""
    publish(str(player_id), kind, data)


def to_all(kind: str, data: dict | None = None) -> None:
    """A hint to every open game, e.g. to_all("setting", {"key": "screen.home"})."""
    publish(None, kind, data)


def kick(player_id) -> None:
    """Close every socket of this player (suspended / left)."""
    publish(str(player_id), CLOSE, {"all": True})


def ticket(db, p) -> dict:
    """A one-time ticket for this player's socket; at most tickets_per_min a minute; active players only."""
    if p.status != "active":
        raise AppError(403, "live.inactive", "帳號目前不能使用")
    rules = setting.get(db, "live_rules")                            # seeded through the admin API
    r = get_redis()
    n = r.incr(K_RATE + str(p.id))                                   # this minute's tickets
    if n == 1:
        r.expire(K_RATE + str(p.id), 60)                             # the window starts with the first ticket
    if n > int(rules["tickets_per_min"]):
        raise AppError(429, "live.too_many", "連線太頻繁，請稍後再試")
    t = secrets.token_urlsafe(24)                                    # 32 characters, unguessable
    r.setex(K_TICKET + t, TICKET_TTL, json.dumps({"pid": str(p.id), "max_sockets": int(rules.get("max_sockets", 1)),   # owner 12-02: default 1
                                                  "max_bytes": int(rules["max_msg_bytes"]), "origins": rules["origins"]}))   # the socket needs no DB
    return {"ticket": t}


def _redeem(t: str) -> dict | None:
    """The ticket's content, once: read and delete in one step."""
    k = K_TICKET + t
    raw, _ = get_redis().pipeline().get(k).delete(k).execute()
    return json.loads(raw) if raw else None


async def serve(ws: WebSocket, t: str) -> None:
    """One open game: check ticket and origin, keep the socket (closing this player's oldest beyond max_sockets),
    answer the page's ping, forget it on close."""
    tk = _redeem(t) if t else None
    if not tk:                                                       # no / used / old ticket
        await ws.close(code=4401)
        return
    if ws.headers.get("origin") not in tk["origins"]:                # only the game's own sites
        await ws.close(code=4403)
        return
    await ws.accept()
    _start()                                                         # this worker listens from its first socket on
    pid, sid = tk["pid"], secrets.token_hex(8)
    _socks.setdefault(pid, {})[sid] = ws
    _trim(pid, sid, tk["max_sockets"])                               # too many open games: the oldest close
    try:
        while True:
            m = await ws.receive_text()
            if len(m.encode()) > tk["max_bytes"]:                    # the page only ever sends "ping"
                await ws.close(code=1009)
                break
            if m == "ping":                                          # heartbeat (every 25 s)
                await ws.send_text('{"kind":"pong","data":{}}')
    except WebSocketDisconnect:                                      # the game closed or the line dropped
        pass
    finally:
        _forget(pid, sid)


def _trim(pid: str, sid: str, keep: int) -> None:
    """Record this socket for the player (all workers); beyond keep, the oldest are closed wherever they are."""
    r, k = get_redis(), K_SOCKS + pid
    r.zadd(k, {sid: now_ms()})
    r.expire(k, 86400)                                               # a crashed worker's ids fade within a day
    ids = r.zrange(k, 0, -1)                                         # oldest first
    old = ids[:-keep] if keep > 0 else []
    if old:
        r.zrem(k, *old)
        publish(pid, CLOSE, {"ids": old})


def _forget(pid: str, sid: str) -> None:
    s = _socks.get(pid, {})
    s.pop(sid, None)
    if not s:
        _socks.pop(pid, None)                                        # no open game left for this player here
    get_redis().zrem(K_SOCKS + pid, sid)


def _start() -> None:
    global _task
    if _task is None or _task.done():                                # first socket, or the listener ended
        _task = asyncio.get_running_loop().create_task(listen(_deliver))


async def _deliver(m: dict) -> None:
    """One message from the channel: close sockets, or send the hint to that player's sockets on this worker / all."""
    to, kind, data = m.get("to"), m.get("kind"), m.get("data") or {}
    if kind == CLOSE:                                                # never forwarded to a page
        for sid, w in list(_socks.get(to, {}).items()):
            if data.get("all") or sid in data.get("ids", []):
                try:
                    await w.close(code=4409)                         # replaced by a newer game / account closed
                except Exception:
                    pass
        return
    targets = [w for s in _socks.values() for w in s.values()] if to is None else list(_socks.get(to, {}).values())
    text = json.dumps({"kind": kind, "data": data})
    for w in targets:
        try:
            await w.send_text(text)
        except Exception:                                            # closing right now: its own loop removes it
            pass
