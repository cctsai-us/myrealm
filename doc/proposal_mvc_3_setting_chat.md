# MVC 改寫 第 3 組：setting + chat（提案，待核准）

行為完全不變。資料庫只在 `model/chat.py` 的 Repo 裡碰。（聊天紀錄改 JSONL 是另一件事，這組先只搬層。）

## `backend/model/chat.py`（Setting、ChatMessage 不變，檔尾新增）

```python
class SettingRepo:
    """Every read and write of game.setting."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, key: str) -> Optional[Setting]:
        return self.db.get(Setting, key)                             # None when missing

    def all(self) -> list[Setting]:
        return list(self.db.scalars(select(Setting).order_by(Setting.key)))   # by key

    def put(self, key: str, value: Any, note: Optional[str], now: int) -> Setting:
        """Insert or replace one setting; commit; read back."""
        stmt = insert(Setting).values(key=key, value=value, note=note, updated_at=now)
        self.db.execute(stmt.on_conflict_do_update(index_elements=[Setting.key],
                                                   set_={"value": value, "note": note, "updated_at": now}))
        self.db.commit()
        s = self.db.get(Setting, key)
        self.db.refresh(s)                                           # what the DB holds
        return s

    def delete(self, s: Setting) -> None:
        self.db.delete(s)
        self.db.commit()


class ChatRepo:
    """Every read and write of game.chat_message."""

    def __init__(self, db: Session):
        self.db = db

    def seen(self, line_message_id: str) -> bool:
        """LINE may deliver the same event twice: True when this message id is already stored."""
        return self.db.scalars(select(ChatMessage.id).where(ChatMessage.line_message_id == line_message_id)).first() is not None

    def add(self, m: ChatMessage) -> ChatMessage:
        self.db.add(m)                                               # one message per call
        self.db.commit()
        return m

    def recent(self, player_id: uuid.UUID, n: int) -> list[ChatMessage]:
        """The last n messages, oldest first."""
        return list(self.db.scalars(select(ChatMessage).where(ChatMessage.player_id == player_id)
                                    .order_by(ChatMessage.at.desc()).limit(n)))[::-1]

    def rollback(self) -> None:
        self.db.rollback()                                           # after an error, keep the session usable
```
新增 import：`select`、`insert`（postgresql）、`Session`。

## `backend/controller/setting.py`

```python
def get(db, key: str, default: Any = _MISSING) -> Any:
    """The setting's value; KeyError when missing and no default was given."""
    s = SettingRepo(db).get(key)
    if s is None:
        if default is _MISSING:
            raise KeyError(f"setting {key} is missing (seed it through the admin API)")
        return default
    return s.value


def view(s) -> dict:                                                 # moved here from router/admin.py
    return {"key": s.key, "value": s.value, "note": s.note, "updated_at": s.updated_at}


def all_views(db) -> list[dict]:
    return [view(s) for s in SettingRepo(db).all()]


def one_view(db, key: str) -> dict:
    s = SettingRepo(db).get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")      # same code and message as before
    return view(s)


def put(db, key: str, value: Any, note: str | None) -> dict:
    return view(SettingRepo(db).put(key, value, note, now_ms()))


def delete(db, key: str) -> None:
    r = SettingRepo(db)
    s = r.get(key)
    if s is None:
        raise AppError(404, "setting.not_found", f"沒有 {key}")
    r.delete(s)
```

## `backend/router/admin.py`（四個 settings 路由改成一行呼叫 controller；不再 import sqlalchemy、Setting）

```python
@router.get("/settings")
def list_settings(db: Session = Depends(get_db)) -> list[dict]:
    return setting.all_views(db)

@router.get("/settings/{key}")
def get_setting(key: str, db: Session = Depends(get_db)) -> dict:
    return setting.one_view(db, key)

@router.put("/settings/{key}")
def put_setting(key: str, value: Any = Body(..., embed=True), note: str | None = Body(None, embed=True),
                db: Session = Depends(get_db)) -> dict:
    return setting.put(db, key, value, note)

@router.delete("/settings/{key}")
def delete_setting(key: str, db: Session = Depends(get_db)) -> dict:
    setting.delete(db, key)
    return {"ok": True}
```
（原本用 `HTTPException(404, detail={...})`，改成 `AppError(404, ...)`：回傳的 JSON 一樣是 `{"detail": {"code","message"}}`。）

## `backend/controller/maid_chat.py`（三處）

- `store_in`：`if line_message_id and ChatRepo(db).seen(line_message_id): return None`；`return ChatRepo(db).add(m)`。
- `answer`：`recent = ChatRepo(db).recent(player.id, HISTORY)`。
- `reply`：兩處 `db.add(out); db.commit()` 改成 `ChatRepo(db).add(out)`。
- 拿掉 `from sqlalchemy import select`。

## `backend/controller/line_webhook.py`

- `db.rollback()` 改成 `ChatRepo(db).rollback()`。

## 驗證
拋棄式資料庫跑全部 `tests/`（含 test_chat、test_admin_access）；grep 確認 controller 與 router 沒有 sqlalchemy；
實際網址 `GET /api/v1/admin/settings` 回 200、筆數與改前相同。
