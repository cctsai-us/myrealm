"""LINE Messaging API (the maid's official account): reply to a message, show the typing indicator.
LINE_OA_TOKEN (long-lived channel access token) from envs/.env.<env>. Errors are raised with the type only."""
from __future__ import annotations

import os

import httpx

API = "https://api.line.me/v2/bot"


class LineError(Exception):
    pass


def _post(path: str, body: dict) -> None:
    h = {"Authorization": f"Bearer {os.environ['LINE_OA_TOKEN']}"}   # never logged
    try:
        r = httpx.post(f"{API}{path}", json=body, headers=h, timeout=10)
    except httpx.HTTPError as e:
        raise LineError(f"LINE {path}: {type(e).__name__}") from e
    if r.status_code >= 300:
        raise LineError(f"LINE {path}: {r.status_code} {r.text[:300]}")


def reply(reply_token: str, texts: list[str]) -> None:
    """Answer with the token of the player's message (free; one use; must be used soon)."""
    _post("/message/reply", {"replyToken": reply_token, "messages": [{"type": "text", "text": t[:5000]} for t in texts[:5]]})


def typing(user_id: str, seconds: int = 20) -> None:
    """The '...' indicator in the player's chat while the maid thinks (5-60 s, multiple of 5)."""
    _post("/chat/loading/start", {"chatId": user_id, "loadingSeconds": max(5, min(60, seconds // 5 * 5))})
