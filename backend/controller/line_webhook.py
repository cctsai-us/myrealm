"""LINE webhook: check that LINE sent it, then handle each event (follow, text message) in the background."""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os

from controller import maid_chat, player, setting                    # setting: the follow nudge text (game.setting)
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
            p = player.sign_in(db, uid, None)                        # same provider: same id as the MINI App
            kind = ev.get("type")
            if kind == "follow" and ev.get("replyToken"):            # just added the maid as a friend
                maid_chat.reply(db, p, ev["replyToken"], nudge=setting.get(db, "chat_follow_nudge"))   # text lives in game.setting, managed on the admin site
            elif kind == "message" and (ev.get("message") or {}).get("type") == "text":
                if maid_chat.store_in(db, p, ev["message"]["text"][:2000], ev["message"].get("id")):
                    maid_chat.reply(db, p, ev["replyToken"])
    except Exception:  # noqa: BLE001 - LINE already got its 200; keep the error in the log
        log.exception("webhook events")
        ChatRepo(db).rollback()
    finally:
        gen.close()                                                  # runs get_db's finally: db.close()
