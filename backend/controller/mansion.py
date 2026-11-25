"""The player's mansion (霧之館): rolled once with gen_personas.roll_mansion, its floor-plan cells with lock state.
Which rooms start unlocked: setting `mansion_initial_rooms` (list of room ids)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from uuid_utils.compat import uuid7

from controller import asset, setting
from helper.errors import AppError
from helper.time import now_ms
from model.mansion import Mansion, MansionRoom
from model.player import Player
from provider import personas

ROLL_TRIES = 20                                                      # full names collide rarely: roll again


def _of(db: Session, player_id: uuid.UUID) -> Mansion | None:
    return db.scalars(select(Mansion).where(Mansion.player_id == player_id)).first()


def _roll(db: Session, player_id: uuid.UUID) -> None:
    initial = set(setting.get(db, "mansion_initial_rooms", []))
    version = personas.mansion_traits_version()
    for _ in range(ROLL_TRIES):
        seed = personas.new_seed()
        m = personas.roll_mansion(seed)
        if db.scalars(select(Mansion.id).where(Mansion.full_name == m["full_name"])).first():
            continue                                                 # name taken: next seed
        detail = {k: v for k, v in m.items() if k not in ("rooms", "floor_plan")}
        row = Mansion(id=uuid7(), player_id=player_id, seed=seed, full_name=m["full_name"], name=m["name"],
                      number=m["number"], destination_id=m["destination"]["id"], style_id=m["style"]["id"],
                      coastal=bool(m["destination"]["coastal"]), traits_version=version, detail=detail,
                      rooms=m["rooms"], floor_plan=m["floor_plan"])
        db.add(row)
        try:
            db.flush()                                               # the mansion before its rooms
        except IntegrityError:
            db.rollback()
            if _of(db, player_id):
                return
            continue
        now = now_ms()
        for f in m["floor_plan"]:
            for cell in f["cells"]:
                open_ = cell["room"] in initial
                db.add(MansionRoom(mansion_id=row.id, room=cell["room"], floor=f["floor"], slot=cell["slot"],
                                   zh=cell["zh"], state="unlocked" if open_ else "locked",
                                   unlocked_at=now if open_ else None))
        try:
            db.commit()
            return
        except IntegrityError:                                       # concurrent first call, or the name just got taken
            db.rollback()
            if _of(db, player_id):
                return
    raise AppError(503, "mansion.roll_failed", "暫時無法產生宅邸，請稍後再試")


def mine(db: Session, p: Player) -> dict:
    """The player's mansion; rolled on the first call."""
    m = _of(db, p.id)
    if m is None:
        _roll(db, p.id)
        m = _of(db, p.id)
    return view(db, m)


def view(db: Session, m: Mansion) -> dict:
    rooms = db.scalars(select(MansionRoom).where(MansionRoom.mansion_id == m.id)).all()
    state = {r.room: {"state": r.state, "unlocked_at": r.unlocked_at} for r in rooms}
    plan = [{**f, "cells": [{**c, **state.get(c["room"], {})} for c in f["cells"]]} for f in m.floor_plan]
    d = m.detail
    return {"id": str(m.id), "full_name": m.full_name, "name": m.name, "number": m.number,
            "destination": d["destination"], "style": d["style"],
            "attributes": {k: v for k, v in d.items() if isinstance(v, dict) and k not in ("destination", "style")},
            "rare": d.get("rare", []), "rooms": m.rooms, "floor_plan": plan,
            "images": [asset.public(a) for a in asset.approved(db, mansion_id=m.id)]}


def unlock(db: Session, mansion_id: uuid.UUID, room: str) -> dict:
    """Unlock one room (idempotent)."""
    r = db.get(MansionRoom, (mansion_id, room))
    if r is None:
        raise AppError(404, "mansion.no_room", "沒有這個房間")
    if r.state != "unlocked":
        r.state, r.unlocked_at = "unlocked", now_ms()
        db.commit()
    return {"room": r.room, "state": r.state, "unlocked_at": r.unlocked_at}


def full_names(db: Session, player_ids: list) -> dict:
    """player_id -> mansion full name (the public name on leaderboards)."""
    if not player_ids:
        return {}
    return dict(db.execute(select(Mansion.player_id, Mansion.full_name).where(Mansion.player_id.in_(player_ids))).all())
