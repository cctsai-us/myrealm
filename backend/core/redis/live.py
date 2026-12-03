"""即時推播 (owner 12-02): one Redis channel shared by every API worker. publish() from any controller (sync); each
worker's listen() forwards a message to the sockets it holds. Nothing is stored: a message nobody listens to is gone,
so a push is only a hint and the pages still read their data through the API."""
import asyncio                                                       # the listener runs on the worker's event loop
import json                                                          # messages are JSON text
import logging                                                       # exception types only
from typing import Awaitable, Callable, Optional                     # the callback type

import redis.asyncio as aredis                                       # same redis-py package, async side (listener)

from core.redis import REDIS_URL, get_redis                          # the same Redis as the rest (dev db 0)

CHANNEL = "myrealm:live"                                             # one channel: player hints and game-wide updates
log = logging.getLogger("live")                                      # warnings without secrets


def publish(to: Optional[str], kind: str, data: Optional[dict] = None) -> None:
    """to: a player id (that player's open games) or None (every open game). Never raises: a lost hint is caught up
    by the page's slow poll."""
    try:
        get_redis().publish(CHANNEL, json.dumps({"to": to, "kind": kind, "data": data or {}}))   # all workers get it
    except Exception as e:                                           # Redis down
        log.warning("live publish failed: %s", type(e).__name__)


async def listen(on_message: Callable[[dict], Awaitable[None]]) -> None:
    """Forever: subscribe, hand each message to on_message; reconnect after 2 s when Redis drops."""
    while True:
        try:
            r = aredis.from_url(REDIS_URL, decode_responses=True)    # its own connection: a subscriber can do nothing else
            ps = r.pubsub()
            await ps.subscribe(CHANNEL)
            async for m in ps.listen():                              # blocks until the next message
                if m.get("type") == "message":                       # skip the subscribe confirmation
                    await on_message(json.loads(m["data"]))
        except asyncio.CancelledError:                               # the worker is stopping
            raise
        except Exception as e:                                       # Redis gone or a bad message
            log.warning("live listen: %s", type(e).__name__)
            await asyncio.sleep(2)                                   # then subscribe again
