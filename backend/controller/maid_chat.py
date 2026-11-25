"""The maid answers the player in the LINE chat.
Her system prompt is the setting `maid_chat_system` (a template, edited through the admin API, never in code), filled
with the player's CHOSEN maid (her rolled persona snapshot and the name the player gave her), followed by the setting
`maid_chat_about` filled with her about (birthday, likes ...). A player who has not chosen a maid yet gets the fixed
setting `chat_no_maid_reply` (no AI call). The answer comes from Gemma through gpu_mgmt."""
from __future__ import annotations

import logging
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from controller import maid, setting
from model.chat import ChatMessage
from model.player import Player
from provider import gpu_mgmt, line_messaging

log = logging.getLogger("maid_chat")
HISTORY = 20                                                         # earlier messages the maid sees


def _vals(items) -> str:
    """about entries are [{"v", "say"}] (or plain strings): their values joined."""
    if isinstance(items, list):
        return "、".join(i["v"] if isinstance(i, dict) else str(i) for i in items)
    return str(items or "")


def system_prompt(db: Session, player: Player, persona: dict) -> str:
    pe, about = persona["personality"], persona["about"]
    prompt = setting.get(db, "maid_chat_system").format(
        maid_name=persona["name"], role=persona["role"].get("zh", ""), traits=pe.get("traits", ""),
        speech=pe.get("speech", ""), remonstrance=pe.get("remonstrance", ""), catchphrase=pe.get("catchphrase", ""),
        player_name=player.display_name or "主人")
    tpl = setting.get(db, "maid_chat_about", None)                   # optional: her likes etc.
    if tpl:
        prompt += "\n\n" + tpl.format(maid_name=persona["name"], **{k: _vals(v) for k, v in about.items()})
    return prompt


def store_in(db: Session, player: Player, text: str, line_message_id: str | None) -> ChatMessage | None:
    """The player's message, stored once (LINE may deliver the same event twice)."""
    if line_message_id and db.scalars(select(ChatMessage).where(ChatMessage.line_message_id == line_message_id)).first():
        return None                                                  # redelivery: already handled
    m = ChatMessage(player_id=player.id, direction="in", text=text, line_message_id=line_message_id, status="stored")
    db.add(m)
    db.commit()
    return m


def answer(db: Session, player: Player, persona: dict, nudge: str | None = None) -> str:
    """The maid's next line, from the recent conversation (nudge: a stage direction instead of a player message)."""
    recent = db.scalars(select(ChatMessage).where(ChatMessage.player_id == player.id)
                        .order_by(ChatMessage.at.desc()).limit(HISTORY)).all()[::-1]
    msgs = [{"role": "system", "content": system_prompt(db, player, persona)}]
    msgs += [{"role": "user" if m.direction == "in" else "assistant", "content": m.text} for m in recent]
    if nudge:
        msgs.append({"role": "user", "content": nudge})
    return gpu_mgmt.chat(os.getenv("MAID_CHAT_KIND", "gemma3_12b_chat"), msgs, float(os.getenv("MAID_CHAT_WAIT_S", "50")))


def reply(db: Session, player: Player, reply_token: str, nudge: str | None = None) -> None:
    """Think (typing indicator), answer, send with the reply token; every outcome is stored.
    No chosen maid yet: the fixed setting `chat_no_maid_reply` (open the app to choose), no AI call."""
    persona = maid.chat_persona(db, player.id)
    if persona is None:
        out = ChatMessage(player_id=player.id, direction="out", text="", status="stored")
        try:
            out.text = setting.get(db, "chat_no_maid_reply")
            line_messaging.reply(reply_token, [out.text])
            out.status = "sent"
        except (line_messaging.LineError, KeyError) as e:
            out.status, out.error = "failed", str(e)[:500]
            log.warning("no-maid reply for %s failed: %s", player.id, e)
        db.add(out)
        db.commit()
        return
    try:
        line_messaging.typing(player.line_user_id, 30)
    except line_messaging.LineError as e:                            # cosmetic only
        log.warning("typing: %s", e)
    out = ChatMessage(player_id=player.id, direction="out", text="", status="stored")
    try:
        out.text = answer(db, player, persona, nudge)
        line_messaging.reply(reply_token, [out.text])
        out.status = "sent"
    except (gpu_mgmt.GpuUnavailable, line_messaging.LineError, KeyError) as e:
        out.status, out.error = "failed", str(e)[:500]
        log.warning("reply for %s failed: %s", player.id, e)
    db.add(out)
    db.commit()
