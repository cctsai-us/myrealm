"""The signed-in player: profile and preferences, consents, behavior events; admin: one player, status."""
import uuid                                                          # path ids
from typing import Any                                               # event detail

from fastapi import APIRouter, Depends, Header, Query                # routes, injection, headers, query params
from pydantic import BaseModel, Field                                # request bodies
from sqlalchemy.orm import Session                                   # type of the injected session only

from controller import battle, letter, pbl, player, slot, sortie                    # everything goes through the controllers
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


class SpinIn(BaseModel):                                             # POST /player/slot/spin
    model_config = {"extra": "forbid"}                               # nothing but bet and spin_id
    bet: int = Field(..., ge=1, le=1000)                             # spins used (one of the slot's bets)
    spin_id: str = Field(..., min_length=36, max_length=36)          # a uuid made by the app: retries are safe


@router.get("/slot")                                                 # the slot: balances, next spin, bets, published odds
def slot_state(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return slot.player_state(db, p)


@router.get("/alerts")                                               # 即時訊息 on the slot (owner 11-29): attacks on you, your attacks that ended
def alerts(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return sortie.alerts(db, p)


@router.get("/sortie")                                               # 出擊準備: maids to send (picture, name, strength, endurance)
def sortie_maids(era: str | None = Query(None, max_length=64), event: str | None = Query(None, max_length=32),
                 p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return sortie.maids(db, p, era, event)                           # era + event: that event's sortie (from its scene)


class BattleIn(BaseModel):                                           # POST /player/battle: Go!
    maid: str = Field(..., max_length=64)                            # the maid sent (uuid)
    era: str | None = Field(None, max_length=64)                     # the event's era (None: from the slot)
    event: str | None = Field(None, max_length=32)                   # era.json event id


class OpenIn(BaseModel):                                             # POST /player/battle/{id}/open
    i: int = Field(..., ge=0, le=9)                                  # which bundle


@router.post("/battle")                                              # Go!: pay, decide, store (owner 12-01)
def start_battle(body: BattleIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.start(db, p, body.maid, body.era, body.event)


@router.get("/battle/current")                                       # the running fight, or the ended one to show
def current_battle(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"battle": battle.current(db, p)}                         # {"battle": null} when there is none


@router.post("/battle/{battle_id}/skip")                             # pay gems: finish now
def skip_battle(battle_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.skip(db, p, battle_id)


@router.post("/battle/{battle_id}/open")                             # open one bundle
def open_bundle(battle_id: uuid.UUID, body: OpenIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.open_bundle(db, p, battle_id, body.i)


@router.get("/letter")                                               # the envelope (owner 11-29): a letter and its scene, at random
def get_letter(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return letter.letter(db, p)


@router.post("/slot/spin")                                           # one spin (server draws and pays; logged)
def slot_spin(body: SpinIn, x_client: str = Header(""), p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    if p.status != "active":                                         # suspended / left players cannot play
        raise AppError(403, "player.inactive", "帳號已停用")
    return slot.player_spin(db, p, body.bet, body.spin_id, player.client_info(x_client))


@router.post("/events")                                              # behavior log from the page
def events(body: EventsIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"stored": player.record(db, p, [e.model_dump() for e in body.events])}   # how many stored


class NewPlayerIn(BaseModel):                                        # POST /admin/players
    display_name: str = Field(..., min_length=1, max_length=50)      # shown in the admin list


@admin_router.get("/players/{player_id}/log")                        # one player's actions, newest first
def player_log(player_id: uuid.UUID, kind: str | None = Query(None, max_length=64), before: int | None = Query(None),
               limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    return player.log(db, player_id, kind, before, limit)


@admin_router.get("/players/{player_id}/ledger")                     # one player's points ledger, newest first
def player_ledger(player_id: uuid.UUID, kind: str | None = Query(None, max_length=64), before: int | None = Query(None),
                  limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    return pbl.ledger(db, player_id, kind, before, limit)


@admin_router.get("/players/{player_id}/pbl")                        # points, badges, leaderboard places
def player_pbl(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.pbl_view(db, player_id)


class StatusIn(BaseModel):
    status: str = Field(..., pattern="^(active|suspended|left)$")
    reason: str = Field(..., min_length=1, max_length=500)


@admin_router.put("/players/{player_id}/status")                     # suspend / restore, with a reason (logged)
def player_status(player_id: uuid.UUID, body: StatusIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return player.set_status(db, player_id, body.status, body.reason, who)


class AdjustIn(BaseModel):
    kind: str = Field(..., min_length=1, max_length=64)
    delta: int = Field(..., ge=-1_000_000_000, le=1_000_000_000)
    reason: str = Field(..., min_length=1, max_length=500)


@admin_router.post("/players/{player_id}/points")                    # give / take points by hand, with a reason (logged)
def player_adjust(player_id: uuid.UUID, body: AdjustIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return player.adjust_points(db, player_id, body.kind, body.delta, body.reason, who)


@admin_router.get("/players/{player_id}/slot")                       # one player's slot totals (spins, spins used, payouts)
def player_slot(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return slot.stats(db, player_id)


@admin_router.post("/players")                                       # a player without LINE / Facebook (admin use only)
def create_player(body: NewPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.create(db, body.display_name))     # the new player (existing view)


@admin_router.get("/players")                                        # list / search, before /players/{player_id}
def list_players(q: str | None = Query(None, max_length=100),
                 status: str | None = Query(None, pattern="^(active|suspended|left)$"),
                 limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                 db: Session = Depends(get_db)) -> dict:
    return player.search(db, q, status, limit, offset)               # {total, players}


@admin_router.get("/players/{player_id}")                            # one player
def get_player(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.get(db, player_id))                # 404 if missing


@admin_router.patch("/players/{player_id}")                          # suspend / reactivate
def set_status(player_id: uuid.UUID, body: AdminPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.update(db, player.get(db, player_id), {"status": body.status}))   # saved, shown
