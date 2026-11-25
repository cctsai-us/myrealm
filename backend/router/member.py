"""Member profile and preferences, consents, behavior events; admin: member status."""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import member
from core.database import get_db
from dependency.admin import admin
from dependency.line import current_player
from helper.errors import AppError
from model.player import Player

router = APIRouter(tags=["member"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


class MemberIn(BaseModel):
    locale: str | None = None
    notify_push: bool | None = None
    quiet_from_min: int | None = None
    quiet_to_min: int | None = None


class ConsentIn(BaseModel):
    kind: str
    version: str
    granted: bool


class EventIn(BaseModel):
    kind: str
    detail: dict[str, Any] = Field(default_factory=dict)


class EventsIn(BaseModel):
    events: list[EventIn]


class AdminMemberIn(BaseModel):
    status: str


@router.get("/member")
def my_member(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    m = member.ensure(db, p.id)
    db.commit()
    return member.view(db, m)


@router.patch("/member")
def update_member(body: MemberIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    changes = body.model_dump(exclude_unset=True)
    if changes.get("locale", "") is None or changes.get("notify_push", False) is None:
        raise AppError(400, "member.null", "locale、notify_push 不可為空")
    return member.view(db, member.update(db, p.id, changes))


@router.post("/member/consents")
def consent(body: ConsentIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"consents": member.add_consent(db, p, body.kind, body.version, body.granted)}


@router.post("/events")
def events(body: EventsIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"stored": member.record(db, p, [e.model_dump() for e in body.events])}


@admin_router.get("/members/{player_id}")
def get_member(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    if db.get(Player, player_id) is None:
        raise AppError(404, "player.not_found", "沒有這位玩家")
    m = member.ensure(db, player_id)
    db.commit()
    return member.view(db, m)


@admin_router.patch("/members/{player_id}")
def set_status(player_id: uuid.UUID, body: AdminMemberIn, db: Session = Depends(get_db)) -> dict:
    if db.get(Player, player_id) is None:
        raise AppError(404, "player.not_found", "沒有這位玩家")
    return member.view(db, member.update(db, player_id, {"status": body.status}))
