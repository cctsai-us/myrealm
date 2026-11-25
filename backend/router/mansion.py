"""The player's mansion; admin: unlock a room."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controller import mansion
from core.database import get_db
from dependency.admin import admin
from dependency.line import current_player
from model.player import Player

router = APIRouter(prefix="/mansion", tags=["mansion"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("")                                                      # rolled on the first call
def my_mansion(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return mansion.mine(db, p)


@admin_router.post("/mansions/{mansion_id}/rooms/{room}/unlock")
def unlock(mansion_id: uuid.UUID, room: str, db: Session = Depends(get_db)) -> dict:
    return mansion.unlock(db, mansion_id, room)
