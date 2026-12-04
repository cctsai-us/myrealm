"""LINE webhook: check that LINE sent it, then sign the player in for each 1:1 event in the background
(owner 12-04: the maid chat is removed, so nothing is replied)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os

from controller import player                                        # sign-in by LINE user id
from core.database import get_db                                     # the one session source, as every router
from model.chat import ChatRepo                                      # rollback after an error

log = logging.getLogger("line_webhook")


def verify(body: bytes, signature: str) -> bool:
    """X-Line-Signature = base64(HMAC-SHA256(channel secret, raw body))."""
    mac = hmac.new(os.environ["LINE_OA_SECRET"].encode(), body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(mac).decode(), signature or "")


def handle(events: list[dict]) -> None:
    """Runs after the 200 went back to LINE (one DB session for the batch)."""
    gen = get_db()                                                   # same generator the routers use
    db = next(gen)                                                   # open the session
    try:
        for ev in events:
            uid = (ev.get("source") or {}).get("userId")
            if not uid or (ev.get("source") or {}).get("type") != "user":   # 1:1 chats only
                continue
            player.sign_in(db, uid, None)                            # same provider: same id as the MINI App
    except Exception:  # noqa: BLE001 - LINE already got its 200; keep the error in the log
        log.exception("webhook events")
        ChatRepo(db).rollback()
    finally:
        gen.close()                                                  # runs get_db's finally: db.close()
