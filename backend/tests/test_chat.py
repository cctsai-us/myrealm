"""LINE chat uses the player's chosen maid; before choosing, a fixed reply from a setting and no AI call.
Fake LINE Messaging API and fake gpu_mgmt; only this test's players and settings."""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from controller import maid_chat
from core.database import SessionLocal
from main import api
from model.chat import ChatMessage
from model.player import Player
from provider import gpu_mgmt, line_messaging

client = TestClient(api)


@pytest.fixture
def fake_out(monkeypatch):
    sent, asked = [], []
    monkeypatch.setattr(line_messaging, "reply", lambda token, texts: sent.append((token, texts)))
    monkeypatch.setattr(line_messaging, "typing", lambda uid, s=20: None)

    def chat(kind, messages, wait_s):
        asked.append(messages)
        return "主人，屬下在。"

    monkeypatch.setattr(gpu_mgmt, "chat", chat)
    return sent, asked


def _out(pid):
    with SessionLocal() as db:
        return db.scalars(select(ChatMessage).where(ChatMessage.player_id == pid, ChatMessage.direction == "out")).all()


def test_no_maid_fixed_reply(players, put_setting, fake_out):
    sent, asked = fake_out
    put_setting("chat_no_maid_reply", "請先打開《我的女僕》選出你的女僕喔。")
    _, pid = players()
    with SessionLocal() as db:
        maid_chat.reply(db, db.get(Player, pid), "rt-1")
    assert sent == [("rt-1", ["請先打開《我的女僕》選出你的女僕喔。"])] and asked == []
    assert [(m.text, m.status) for m in _out(pid)] == [("請先打開《我的女僕》選出你的女僕喔。", "sent")]


def test_chosen_maid_prompt(players, put_setting, fake_out):
    sent, asked = fake_out
    put_setting("maid_chat_system", "你是{maid_name}，{role}。個性：{traits}。主人：{player_name}")
    put_setting("maid_chat_about", "{maid_name}的生日是{birthday}，喜歡{likes}。")
    h, pid = players("阿德")
    cands = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"]
    c = cands[2]
    assert client.post("/api/v1/maid/choose", json={"candidate_id": c["id"], "name": "星"}, headers=h).status_code == 200
    with SessionLocal() as db:
        p = db.get(Player, pid)
        maid_chat.store_in(db, p, "早安", f"m-{uuid.uuid4()}")
        maid_chat.reply(db, p, "rt-2")
    system = asked[0][0]["content"]
    likes = "、".join(x["v"] for x in c["about"]["likes"])
    assert system.startswith(f"你是星，{c['role']}。個性：{c['personality']['traits']}。主人：阿德")
    assert f"星的生日是{c['about']['birthday']}，喜歡{likes}。" in system
    assert asked[0][-1] == {"role": "user", "content": "早安"}
    assert sent == [("rt-2", ["主人，屬下在。"])]
    assert [(m.text, m.status) for m in _out(pid)] == [("主人，屬下在。", "sent")]


def test_follow_nudge_comes_from_setting(players, put_setting, fake_out):
    from controller import line_webhook                              # the webhook's background handler
    sent, asked = fake_out                                           # fake LINE out, fake Gemma
    put_setting("maid_chat_system", "你是{maid_name}，{role}。個性：{traits}。主人：{player_name}")   # this test's setting
    put_setting("chat_follow_nudge", "測試用加好友提示")                 # this test's nudge text
    h, pid = players()                                               # this test's player
    c = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]   # any candidate
    assert client.post("/api/v1/maid/choose", json={"candidate_id": c["id"], "name": "星"}, headers=h).status_code == 200
    with SessionLocal() as db:
        uid = db.get(Player, pid).line_user_id                      # her LINE user id
    line_webhook.handle([{"type": "follow", "replyToken": "rt-f", "source": {"type": "user", "userId": uid}}])
    assert asked[0][-1] == {"role": "user", "content": "測試用加好友提示"}   # Gemma got the setting's text
    assert sent == [("rt-f", ["主人，屬下在。"])]                      # the reply went out
    assert [(m.text, m.status) for m in _out(pid)] == [("主人，屬下在。", "sent")]   # and was stored
