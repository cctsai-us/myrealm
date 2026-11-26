# MVC 第 4 組：mansion（提案，待核准）

## 檔案
```
backend/
├── model/mansion.py        [修改] 新增 MansionRepo（資料庫只在這裡）
└── controller/mansion.py   [修改] 只呼叫 MansionRepo；刪除 _of()；不再 import sqlalchemy
```
router/mansion.py、tests/ 不動。對外行為不變。

## `backend/model/mansion.py`（完整）
```python
"""Mansions (gen_personas.roll_mansion snapshots), each floor-plan cell's lock state, and MansionRepo: every DB read
and write of them."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB columns, nullable columns

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, Text, UniqueConstraint, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.exc import IntegrityError                            # unique clash on insert
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here


class Mansion(IdMixin, AuditMixin, Base):
    __tablename__ = "mansion"                                        # one per player
    __table_args__ = {"schema": SCHEMA}                              # game.mansion
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"),
                                                 nullable=False, unique=True)   # owner; deleted with the player
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)    # roll_mansion seed
    full_name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # 名稱・編號
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 兩字＋館
    number: Mapped[str] = mapped_column(Text, nullable=False)        # 000-999
    destination_id: Mapped[str] = mapped_column(Text, nullable=False)   # mansion_traits destinations[].id
    style_id: Mapped[str] = mapped_column(Text, nullable=False)      # mansion_traits styles key
    coastal: Mapped[bool] = mapped_column(Boolean, nullable=False)   # by the sea
    traits_version: Mapped[int] = mapped_column(Integer, nullable=False)   # mansion_traits.json version used
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False)       # the rolled traits
    rooms: Mapped[Any] = mapped_column(JSONB, nullable=False)        # room list
    floor_plan: Mapped[Any] = mapped_column(JSONB, nullable=False)   # floors and cells


class MansionRoom(Base):
    __tablename__ = "mansion_room"                                   # one per floor-plan cell
    __table_args__ = (UniqueConstraint("mansion_id", "slot"), {"schema": SCHEMA})   # one room per slot
    mansion_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.mansion.id", ondelete="CASCADE"), primary_key=True)   # whose
    room: Mapped[str] = mapped_column(Text, primary_key=True)        # room id
    floor: Mapped[str] = mapped_column(Text, nullable=False)         # 1F, 2F
    slot: Mapped[str] = mapped_column(Text, nullable=False)          # cell in the plan
    zh: Mapped[str] = mapped_column(Text, nullable=False)            # room name shown
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'locked'"))   # locked / unlocked
    unlocked_at: Mapped[Optional[int]] = mapped_column(BigInteger)   # unix ms


class MansionRepo:
    """Every read and write of game.mansion and game.mansion_room."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def of_player(self, player_id: uuid.UUID) -> Optional[Mansion]:
        return self.db.scalars(select(Mansion).where(Mansion.player_id == player_id)).first()   # None: not rolled yet

    def name_taken(self, full_name: str) -> bool:
        return self.db.scalars(select(Mansion.id).where(Mansion.full_name == full_name)).first() is not None   # unique name

    def add_with_rooms(self, m: Mansion, rooms: list[MansionRoom]) -> bool:
        """Mansion, then its rooms, one commit. False on a unique clash (same player at once / name just taken)."""
        self.db.add(m)                                               # the mansion row
        try:
            self.db.flush()                                          # before its rooms (FK)
            self.db.add_all(rooms)                                   # every cell
            self.db.commit()                                         # all or nothing
            return True                                              # stored
        except IntegrityError:                                       # clash
            self.db.rollback()                                       # session usable again
            return False                                             # caller looks again or rolls a new name

    def rooms(self, mansion_id: uuid.UUID) -> list[MansionRoom]:
        return list(self.db.scalars(select(MansionRoom).where(MansionRoom.mansion_id == mansion_id)))   # all cells

    def room(self, mansion_id: uuid.UUID, room: str) -> Optional[MansionRoom]:
        return self.db.get(MansionRoom, (mansion_id, room))         # composite key; None when missing

    def unlock(self, r: MansionRoom, at: int) -> MansionRoom:
        r.state, r.unlocked_at = "unlocked", at                      # open it now
        self.db.commit()                                             # saved
        return r                                                     # the updated row

    def full_names(self, player_ids: list) -> dict:
        return dict(self.db.execute(select(Mansion.player_id, Mansion.full_name)
                                    .where(Mansion.player_id.in_(player_ids))).all())   # player_id -> full name
```

## `backend/controller/mansion.py`（完整）
```python
"""The player's mansion (霧之館): rolled once with gen_personas.roll_mansion, its floor-plan cells with lock state.
Which rooms start unlocked: setting `mansion_initial_rooms`. All DB access through model.mansion.MansionRepo."""
from __future__ import annotations                                   # type hints as text

import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids, as yoii

from controller import asset, setting                                # approved images, settings
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # unix ms
from model.mansion import Mansion, MansionRepo, MansionRoom          # Repo only; no sqlalchemy here
from model.player import Player                                      # the caller
from provider import personas                                        # the planning team's generator

ROLL_TRIES = 20                                                      # full names collide rarely: roll again


def _roll(db, player_id: uuid.UUID) -> None:
    """Roll and store the player's mansion; a concurrent first call that stored one first also counts."""
    repo = MansionRepo(db)                                           # DB access
    initial = set(setting.get(db, "mansion_initial_rooms", []))     # rooms open from the start
    version = personas.mansion_traits_version()                      # recorded on the row
    for _ in range(ROLL_TRIES):                                      # a few names may be taken
        seed = personas.new_seed()                                   # fresh seed
        m = personas.roll_mansion(seed)                              # name, traits, floor plan
        if repo.name_taken(m["full_name"]):                          # name in use
            continue                                                 # next seed
        detail = {k: v for k, v in m.items() if k not in ("rooms", "floor_plan")}   # traits only
        row = Mansion(id=uuid7(), player_id=player_id, seed=seed, full_name=m["full_name"], name=m["name"],
                      number=m["number"], destination_id=m["destination"]["id"], style_id=m["style"]["id"],
                      coastal=bool(m["destination"]["coastal"]), traits_version=version, detail=detail,
                      rooms=m["rooms"], floor_plan=m["floor_plan"])  # the mansion row
        now = now_ms()                                               # one time for the open rooms
        rooms = [MansionRoom(mansion_id=row.id, room=c["room"], floor=f["floor"], slot=c["slot"], zh=c["zh"],
                             state="unlocked" if c["room"] in initial else "locked",
                             unlocked_at=now if c["room"] in initial else None)
                 for f in m["floor_plan"] for c in f["cells"]]      # one per cell
        if repo.add_with_rooms(row, rooms) or repo.of_player(player_id):   # stored, or a concurrent call did
            return                                                   # done
    raise AppError(503, "mansion.roll_failed", "暫時無法產生宅邸，請稍後再試")   # all tries clashed


def mine(db, p: Player) -> dict:
    """The player's mansion; rolled on the first call."""
    repo = MansionRepo(db)                                           # DB access
    m = repo.of_player(p.id)                                         # already rolled?
    if m is None:                                                    # first call
        _roll(db, p.id)                                              # make it
        m = repo.of_player(p.id)                                     # read it back
    return view(db, m)                                               # what the app shows


def view(db, m: Mansion) -> dict:
    """The mansion with each cell's lock state and its approved images."""
    state = {r.room: {"state": r.state, "unlocked_at": r.unlocked_at} for r in MansionRepo(db).rooms(m.id)}   # by room
    plan = [{**f, "cells": [{**c, **state.get(c["room"], {})} for c in f["cells"]]} for f in m.floor_plan]   # plan + state
    d = m.detail                                                     # the rolled traits
    return {"id": str(m.id), "full_name": m.full_name, "name": m.name, "number": m.number,
            "destination": d["destination"], "style": d["style"],
            "attributes": {k: v for k, v in d.items() if isinstance(v, dict) and k not in ("destination", "style")},
            "rare": d.get("rare", []), "rooms": m.rooms, "floor_plan": plan,
            "images": [asset.public(a) for a in asset.approved(db, mansion_id=m.id)]}   # approved pictures only


def unlock(db, mansion_id: uuid.UUID, room: str) -> dict:
    """Unlock one room (idempotent)."""
    repo = MansionRepo(db)                                           # DB access
    r = repo.room(mansion_id, room)                                  # the cell
    if r is None:                                                    # no such room
        raise AppError(404, "mansion.no_room", "沒有這個房間")
    if r.state != "unlocked":                                        # already open: nothing to do
        repo.unlock(r, now_ms())                                     # open it
    return {"room": r.room, "state": r.state, "unlocked_at": r.unlocked_at}   # its state now


def full_names(db, player_ids: list) -> dict:
    """player_id -> mansion full name (the public name on leaderboards)."""
    return MansionRepo(db).full_names(player_ids) if player_ids else {}   # nothing asked: nothing
```

## 驗證
拋棄式資料庫跑全部 tests；grep controller 無 sqlalchemy；實際網址 `GET /api/v1/mansion`。
