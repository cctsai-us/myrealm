"""The signed-in player: profile and preferences, consents, behavior events; admin: one player, status."""
import uuid                                                          # path ids
from typing import Any                                               # event detail

from fastapi import APIRouter, Depends                               # routes, injection
from pydantic import BaseModel, Field                                # request bodies
from sqlalchemy.orm import Session                                   # type of the injected session only

from controller import player                                        # everything goes through the controller
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Cloudflare Access
from dependency.line import current_player                           # LINE token -> player
from helper.errors import AppError                                   # 400 on nulls
from model.player import Player                                      # type

router = APIRouter(prefix="/player", tags=["player"])                # /api/v1/player...
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # /api/v1/admin/players...


class PlayerIn(BaseModel):                                           # PATCH /player
    locale: str | None = None                                        # BCP 47
    notify_push: bool | None = None                                  # maid may push
    quiet_from_min: int | None = None                                # quiet hours start, minute of the day
    quiet_to_min: int | None = None                                  # quiet hours end, minute of the day


class ConsentIn(BaseModel):                                          # POST /player/consents
    kind: str                                                        # terms, privacy ...
    version: str                                                     # version agreed to
    granted: bool                                                    # false = withdrawn


class EventIn(BaseModel):                                            # one behavior event
    kind: str                                                        # page_view ...
    detail: dict[str, Any] = Field(default_factory=dict)             # small facts


class EventsIn(BaseModel):                                           # POST /player/events
    events: list[EventIn]                                            # one batch


class AdminPlayerIn(BaseModel):                                      # PATCH /admin/players/{id}
    status: str                                                      # active / suspended / left


@router.get("")                                                      # who am I (signs in on first call)
def me(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return player.view(db, p)                                        # profile + preferences + consents


@router.patch("")                                                    # my preferences
def update_me(body: PlayerIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    changes = body.model_dump(exclude_unset=True)                    # only what was sent
    if changes.get("locale", "") is None or changes.get("notify_push", False) is None:   # explicit null
        raise AppError(400, "player.null", "locale、notify_push 不可為空")
    return player.view(db, player.update(db, p, changes))           # saved, shown


@router.post("/consents")                                            # agree / withdraw
def consent(body: ConsentIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"consents": player.add_consent(db, p, body.kind, body.version, body.granted)}   # the new state


@router.post("/events")                                              # behavior log from the page
def events(body: EventsIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"stored": player.record(db, p, [e.model_dump() for e in body.events])}   # how many stored


@admin_router.get("/players/{player_id}")                            # one player
def get_player(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.get(db, player_id))                # 404 if missing


@admin_router.patch("/players/{player_id}")                          # suspend / reactivate
def set_status(player_id: uuid.UUID, body: AdminPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.update(db, player.get(db, player_id), {"status": body.status}))   # saved, shown
