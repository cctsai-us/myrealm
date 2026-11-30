# 提案：把 Setting、SettingRepo 從 model/chat.py 搬到 model/setting.py（2026-11-27，等老闆說 OK）

只搬位置，程式內容一個字都不改。DB 的表不動（`game.setting` 照舊），不需要 migration。

## 改的檔案
```
backend/model/
├─ setting.py            新增：Setting（表）＋ SettingRepo（原樣搬過來）
├─ chat.py               改：刪掉 Setting、SettingRepo，和只有它們用到的 import
└─ core/__init__.py      改：import 清單加 setting（讓 alembic 和 Base 繼續看得到 game.setting）
backend/controller/
└─ setting.py            改：from model.chat → from model.setting（第 1、6 行）
```
其他地方都沒有 import `Setting` 或 `SettingRepo`（全 repo 查過，tests 和 script 也沒有）。

## 1. `backend/model/setting.py`（新增）
```python
"""Editable settings (prompts, limits and other data that must not live in code): game.setting.
SettingRepo holds every DB read and write of it."""                  # moved from model/chat.py, unchanged
from typing import Any, Optional                                     # JSON value; optional note

from sqlalchemy import BigInteger, Text, select                      # column types; the list query
from sqlalchemy.dialects.postgresql import JSONB, insert             # JSON value column; upsert
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns; the request's session

from model.core.base import NOW_MS, Base                             # server-side now in ms; the one metadata

SCHEMA = "game"                                                      # same schema as before


class Setting(Base):                                                 # one row per key
    __tablename__ = "setting"                                        # same table: game.setting
    __table_args__ = {"schema": SCHEMA}
    key: Mapped[str] = mapped_column(Text, primary_key=True)         # e.g. stamina_initial
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)        # any JSON
    note: Mapped[Optional[str]] = mapped_column(Text)                # what the setting is for
    updated_at: Mapped[int] = mapped_column(BigInteger, server_default=NOW_MS, nullable=False)  # last write, ms


class SettingRepo:                                                   # 第 40–64 行原樣搬過來
    ...                                                              # get / all / put / delete，內容不改
```

## 2. `backend/model/chat.py`（改）
- 刪掉第 16–23 行 `class Setting` 和第 40–64 行 `class SettingRepo`。
- 第 1–2 行的說明改成只寫聊天訊息：`"""Chat messages with the maid; ChatRepo holds every DB read and write of them."""`
- import 拿掉只有 Setting 用到的 `Any`、`JSONB`、`insert`。

## 3. `backend/model/core/__init__.py` 第 3 行
```python
from model import asset, chat, maid, mansion, pbl, player, setting  # noqa: F401,E402  # register game.* tables
```

## 4. `backend/controller/setting.py`
```python
"""Editable settings (game.setting, seeded through the admin API). All DB access through model.setting.SettingRepo."""
from model.setting import SettingRepo                                # Repo only; no sqlalchemy here
```

## 驗證
1. 用可丟棄的測試 DB 跑後端全部測試。
2. 執行 `alembic check`，確認沒有偵測到 schema 差異：表還在、欄位都一樣。
3. dev 網域：`GET /api/v1/admin/settings`，改之前和改之後的回應逐位元組比對要相同。
