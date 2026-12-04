"""遊戲 › 規則 › 玩家等級 (owner 12-04), admin side: the form's codes and the curve preview (no writes here)."""
import uuid                                                          # player ids
from typing import Any                                               # the rules body

from fastapi import APIRouter, Body, Depends                         # route
from sqlalchemy.orm import Session                                   # the DB session type (routers only)

from controller import player_level_page                             # the page's logic
from core.database import get_db                                     # one session per request
from dependency.admin import admin                                   # admins only

router = APIRouter(tags=["player_level"])                            # no player routes here
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/player-level/codes")                             # the form's rows
def codes(db: Session = Depends(get_db)) -> dict:
    return player_level_page.codes(db)


@admin_router.post("/player-level/preview")                          # xp needed per level for unsaved rules (calculates only)
def preview(body: dict[str, Any] = Body(...)) -> list[dict]:
    return player_level_page.preview(body)


@admin_router.get("/player-level/player/{player_id}")                # one player's counts, xp and level
def of_player(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player_level_page.of_player(db, player_id)
