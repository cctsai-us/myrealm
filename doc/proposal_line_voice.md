# 提案（第二步：完整程式碼）：LINE 聊天回覆加上女僕語音（2026-11-23，等老闆說「可以」才寫入）

第一步的檔案結構老闆已說 OK。老闆已決定：A＝文字＋LINE 語音訊息；語音伺服器在 ai-02 第 0 張卡（不經 gpu_mgmt，長期例外）；
開發環境可用林志玲的聲音（授權由老闆處理）。LINE 規格：HTTPS、mp3／m4a、最大 200 MB、`duration` 必填（毫秒）。

---
## 1. `backend/provider/tts.py`【新增】
```python
"""The maid's voice: text -> m4a via the local vLLM-Omni server (ai-02 card 0; owner-approved exception to gpu_mgmt)."""  # what this file is
from __future__ import annotations                                     # postponed type hints

import subprocess                                                      # ffmpeg / ffprobe
import tempfile                                                        # the wav lives only during conversion
import uuid                                                            # unguessable file names
from pathlib import Path                                               # file paths

import httpx                                                           # HTTP client


class TtsError(Exception):                                             # any voice failure; the caller sends text only
    pass                                                               # no extra fields


def speak(text: str, url: str, voice: str, out_dir: Path, timeout_s: float) -> tuple[str, int]:  # -> (file name, duration ms)
    """Ask the server for a wav of `text`, convert it to m4a in out_dir, return its name and length in ms."""  # contract
    try:                                                               # network errors become TtsError
        r = httpx.post(f"{url.rstrip('/')}/v1/audio/speech", timeout=timeout_s,          # OpenAI-style speech endpoint
                       json={"input": text, "voice": voice, "language": "Chinese", "response_format": "wav"})  # whole file
    except httpx.HTTPError as e:                                       # unreachable, timed out, ...
        raise TtsError(f"tts: {type(e).__name__}") from e              # type only, no payload
    if r.status_code != 200:                                           # server refused or failed
        raise TtsError(f"tts: {r.status_code} {r.text[:200]}")         # short reason for the log
    out_dir.mkdir(parents=True, exist_ok=True)                         # ASSET_ROOT/voice on first use
    name = f"{uuid.uuid4().hex}.m4a"                                   # 32 hex + .m4a: the only names the route serves
    target = out_dir / name                                            # where the clip is stored
    with tempfile.NamedTemporaryFile(suffix=".wav") as wav:            # temporary wav, deleted on exit
        wav.write(r.content)                                           # the server's audio
        wav.flush()                                                    # make sure ffmpeg sees all bytes
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav.name,           # read the wav
                            "-c:a", "aac", "-b:a", "64k", str(target)],              # AAC in m4a, 64 kbit/s (speech)
                           capture_output=True, timeout=30)            # never hang the reply
    if p.returncode != 0 or not target.is_file():                      # conversion failed
        raise TtsError("tts: ffmpeg failed")                           # caller sends text only
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",   # read the clip length
                            "-of", "csv=p=0", str(target)], capture_output=True, text=True, timeout=10)  # seconds as text
    try:                                                               # a broken probe is a failure too
        ms = int(float(probe.stdout.strip()) * 1000)                   # LINE wants milliseconds
    except ValueError as e:                                            # empty or garbage output
        raise TtsError("tts: no duration") from e                      # caller sends text only
    return name, ms                                                    # name for the URL, ms for LINE
```

---
## 2. `backend/provider/line_messaging.py`【修改：只換掉 `reply()`】
```python
def reply(reply_token: str, texts: list[str], audio: list[tuple[str, int]] | None = None) -> None:  # texts + optional clips
    """Answer with the token of the player's message: texts, then audio (https url, ms); at most 5 messages."""  # contract
    msgs = [{"type": "text", "text": t[:5000]} for t in texts]         # text messages (LINE limit 5000 chars)
    msgs += [{"type": "audio", "originalContentUrl": u, "duration": ms} for u, ms in (audio or [])]  # voice bubbles
    _post("/message/reply", {"replyToken": reply_token, "messages": msgs[:5]})  # one reply call, LINE max 5 messages
```

---
## 3. `backend/controller/maid_chat.py`【修改】
匯入多一行：
```python
from controller import asset, maid, setting                            # + asset: ASSET_ROOT for the voice folder
from provider import gpu_mgmt, line_messaging, tts                     # + tts: the voice server client
```
新增一個函式（放在 `reply()` 前面）：
```python
def _voice(db: Session, out: ChatMessage) -> list[tuple[str, int]]:    # the voice clip for this answer, or none
    """Speak out.text; on any failure record why and return [] (the text still goes out)."""  # contract
    if str(setting.get(db, "voice_enabled", "false")).lower() != "true":  # switched off in the admin site
        return []                                                      # text only
    try:                                                               # voice must never block the reply
        name, ms = tts.speak(out.text, setting.get(db, "voice_url"), setting.get(db, "voice_name"),  # server + voice
                             asset.root() / "voice", float(setting.get(db, "voice_timeout_s", 8)))   # folder + timeout
    except (tts.TtsError, KeyError) as e:                              # server down, timeout, missing setting
        out.voice_error = str(e)[:300]                                 # stored on the chat row
        log.warning("voice for %s failed: %s", out.player_id, e)        # visible in the API log
        return []                                                      # text only
    out.voice_file, out.voice_ms = name, ms                            # stored on the chat row
    return [(f"{str(setting.get(db, 'voice_public_base')).rstrip('/')}/{name}", ms)]  # the https URL LINE downloads
```
`reply()` 裡送出那兩行改成：
```python
        out.text = answer(db, player, persona, nudge)                  # Gemma's answer (unchanged)
        line_messaging.reply(reply_token, [out.text], _voice(db, out)) # text + her voice (or text only)
```
（還沒選女僕時的固定回覆維持只送文字，不動。）

---
## 4. `backend/router/voice.py`【新增】
```python
"""LINE downloads the maid's voice clips here: no sign-in (LINE's servers fetch them), only <32 hex>.m4a files."""  # purpose
import re                                                              # file-name check

from fastapi import APIRouter, HTTPException                           # route + 404
from fastapi.responses import FileResponse                             # send the file

from controller import asset                                           # ASSET_ROOT

router = APIRouter(prefix="/voice", tags=["voice"])                    # mounted at /api/v1/voice
NAME = re.compile(r"^[0-9a-f]{32}\.m4a$")                              # exactly what tts.speak() writes: no paths


@router.get("/{name}")                                                 # GET /api/v1/voice/<name>
def clip(name: str) -> FileResponse:                                   # one clip
    path = asset.root() / "voice" / name                               # inside the voice folder only
    if not NAME.match(name) or not path.is_file():                     # bad name or missing file
        raise HTTPException(404, detail={"code": "voice.not_found", "message": "沒有這個語音"})  # same answer for both
    return FileResponse(path, media_type="audio/mp4")                  # m4a = audio/mp4
```

---
## 5. `backend/model/chat.py`【修改：`ChatMessage` 加 3 行】
```python
    voice_file: Mapped[Optional[str]] = mapped_column(Text)            # the clip's file name in ASSET_ROOT/voice
    voice_ms: Mapped[Optional[int]] = mapped_column(Integer)           # its length (sent to LINE)
    voice_error: Mapped[Optional[str]] = mapped_column(Text)           # why there was no clip (text went alone)
```
（檔頭的 `from sqlalchemy import ...` 加上 `Integer`。）

---
## 6. `backend/migrations/versions/0010_chat_voice.py`【新增】
```python
"""chat_message: the maid's voice clip of each answer (owner 2026-11-23: text + LINE audio message)."""  # why
from alembic import op                                                 # migration operations

revision = "0010"                                                      # this migration
down_revision = "0009"                                                 # follows the maid pool
branch_labels = None                                                   # no branches
depends_on = None                                                      # no cross-branch dependency


def upgrade() -> None:                                                 # add the columns
    op.execute("""
    ALTER TABLE game.chat_message
      ADD COLUMN voice_file text,   -- clip file name (32 hex + .m4a)
      ADD COLUMN voice_ms integer,  -- clip length in ms
      ADD COLUMN voice_error text;  -- why no clip
    """)                                                               # nullable: old rows and text-only answers


def downgrade() -> None:                                               # remove them again
    op.execute("ALTER TABLE game.chat_message DROP COLUMN voice_file, DROP COLUMN voice_ms, DROP COLUMN voice_error")  # undo
```

---
## 7. `backend/main.py`【修改：加 2 行】
```python
from router.voice import router as voice_router                       # noqa: E402  the voice clip route
api.include_router(voice_router, prefix="/api/v1")                    # /api/v1/voice/{name}.m4a
```

---
## 8. `backend/tests/test_voice.py`【新增】
```python
"""Voice on LINE answers: a fake voice server and fake LINE; only this test's players, settings and files."""  # scope
import uuid                                                            # unique names

import pytest                                                          # fixtures
from fastapi.testclient import TestClient                              # call the API
from sqlalchemy import select                                          # read rows back

from controller import maid_chat                                       # the code under test
from core.database import SessionLocal                                 # DB session
from main import api                                                   # the app
from model.chat import ChatMessage                                     # chat rows
from provider import gpu_mgmt, line_messaging, tts                     # things we fake

client = TestClient(api)                                               # HTTP client for the route


@pytest.fixture
def voice_env(monkeypatch, tmp_path, chosen_player, set_setting):      # chosen_player / set_setting: test_chat.py fixtures, moved to conftest
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                    # clips go to a temp folder
    sent = []                                                          # what LINE received
    monkeypatch.setattr(line_messaging, "reply", lambda tok, texts, audio=None: sent.append((texts, audio or [])))  # fake LINE
    monkeypatch.setattr(line_messaging, "typing", lambda uid, s=20: None)  # no typing indicator
    monkeypatch.setattr(gpu_mgmt, "chat", lambda kind, msgs, wait_s: "主人，屬下在。")  # fake Gemma
    for k, v in {"voice_enabled": "true", "voice_url": "http://tts.test", "voice_name": "voice",  # this test's settings
                 "voice_public_base": "https://example.test/api/v1/voice", "voice_timeout_s": 2}.items():
        set_setting(k, v)                                              # removed again by the fixture
    return sent, tmp_path                                              # for the tests


def _last_out(player_id):                                              # the newest answer row of this player
    with SessionLocal() as db:                                         # fresh session
        return db.scalars(select(ChatMessage).where(ChatMessage.player_id == player_id, ChatMessage.direction == "out")
                          .order_by(ChatMessage.at.desc())).first()    # newest first


def test_answer_has_text_and_voice(voice_env, chosen_player, monkeypatch):  # the normal case
    sent, root = voice_env                                             # fakes
    def speak(text, url, voice, out_dir, timeout_s):                   # fake server: writes a small file
        out_dir.mkdir(parents=True, exist_ok=True)                     # voice folder
        name = uuid.uuid4().hex + ".m4a"                               # same shape as the real one
        (out_dir / name).write_bytes(b"m4a")                           # fake content
        return name, 1234                                              # 1.234 s
    monkeypatch.setattr(tts, "speak", speak)                           # use the fake
    p, token = chosen_player()                                         # a player with a chosen maid
    with SessionLocal() as db:                                         # run the reply
        maid_chat.reply(db, db.merge(p), token)                        # the code under test
    texts, audio = sent[-1]                                            # what LINE got
    assert texts == ["主人，屬下在。"] and audio[0][1] == 1234          # text + one clip with its length
    row = _last_out(p.id)                                              # read the row back from the DB
    assert row.voice_ms == 1234 and audio[0][0].endswith(row.voice_file)  # stored and linked
    r = client.get(f"/api/v1/voice/{row.voice_file}")                  # LINE downloading it
    assert r.status_code == 200 and r.content == b"m4a"                # served as is


def test_voice_failure_sends_text_only(voice_env, chosen_player, monkeypatch):  # server down
    sent, _ = voice_env                                                # fakes
    monkeypatch.setattr(tts, "speak", lambda *a, **k: (_ for _ in ()).throw(tts.TtsError("tts: ConnectError")))  # always fails
    p, token = chosen_player()                                         # a player with a chosen maid
    with SessionLocal() as db:                                         # run the reply
        maid_chat.reply(db, db.merge(p), token)                        # the code under test
    assert sent[-1] == (["主人，屬下在。"], [])                          # text only
    assert _last_out(p.id).voice_error == "tts: ConnectError"          # reason stored


@pytest.mark.parametrize("name", ["../x.m4a", "abc.m4a", "0" * 32 + ".wav", "0" * 32 + ".m4a"])  # bad or missing names
def test_route_serves_only_clip_names(voice_env, name):                # no path tricks
    assert client.get(f"/api/v1/voice/{name}").status_code == 404      # all refused the same way
```

## 9. `backend/tests/test_chat.py`【修改：假的 LINE 多收一個參數】
```python
    monkeypatch.setattr(line_messaging, "reply", lambda token, texts, audio=None: sent.append((token, texts)))  # + audio
```
（`chosen_player`、`set_setting` 兩個夾具若目前只在 test_chat.py，搬到 conftest.py 共用；搬的時候貼出原碼給老闆看。）

---
## 10. `script/seed/settings.json`【修改：加 5 個設定】
```json
"voice_enabled": {"value": "true", "note": "女僕回覆是否附語音"},
"voice_url": {"value": "http://127.0.0.1:8093", "note": "語音伺服器（ai-02 第 0 張卡）"},
"voice_name": {"value": "voice", "note": "語音伺服器上的聲音名稱"},
"voice_public_base": {"value": "https://mymaid-dev1.yoii.ai/api/v1/voice", "note": "LINE 下載音檔的網址前綴"},
"voice_timeout_s": {"value": 8, "note": "語音超過幾秒就只送文字"}
```
（寫入方式照現有：`script/seed_settings.py` 呼叫後台 API。）

---
## 11. `~/.config/systemd/user/myrealm-tts.service`【新增】（systemd 不支援行尾註解，註解寫在上一行）
```ini
[Unit]
# what runs here
Description=myrealm maid voice (vLLM-Omni, Qwen3-TTS 林志玲 merged, ai-02 card 0, 127.0.0.1:8093)

[Service]
# card 0 only; vLLM-Omni's own environment first on PATH
Environment=CUDA_VISIBLE_DEVICES=0 PATH=%h/anaconda3/envs/vllm_omni/bin:/usr/bin:/bin
# vLLM writes caches relative to the working directory
WorkingDirectory=/tmp
# the merged 林志玲 model, single-GPU deploy config, local port only, served name used in logs
ExecStart=%h/anaconda3/envs/vllm_omni/bin/vllm serve /media/cctsai/ai-data-02/cctsai/tts_train/林志玲/merged_s035 --deploy-config %h/anaconda3/envs/vllm_omni/lib/python3.12/site-packages/vllm_omni/deploy/qwen3_tts.yaml --omni --host 127.0.0.1 --port 8093 --trust-remote-code --served-model-name linzhiling
# come back after a crash
Restart=on-failure
# loading takes ~6 min; do not hammer
RestartSec=30

[Install]
# start with the user's session
WantedBy=default.target
```

---
## 驗證（寫入後，真實網址＋真實 LINE）
1. 後端測試全過（可丟棄的資料庫，假語音伺服器）。
2. 老闆用 LINE 傳一句 → 收到文字＋語音泡泡，是林志玲的聲音、內容和文字一致。
3. 從資料庫讀回那則 `chat_message`：`voice_file`、`voice_ms` 有值。
4. 停掉語音伺服器再傳一句 → 只收到文字，`voice_error` 有原因。
5. 量：從傳出到收到的總時間。

## 要老闆決定
這份程式可以寫入嗎？
