"""The signed-in player."""
from fastapi import APIRouter, Depends

from controller import player                                        # view
from dependency.line import current_player                           # LINE token -> player
from model.player import Player

router = APIRouter(tags=["player"])


@router.get("/me")                                                   # who am I (signs in on first call)
def me(p: Player = Depends(current_player)) -> dict:
    return player.view(p)
