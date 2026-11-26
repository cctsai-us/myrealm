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
