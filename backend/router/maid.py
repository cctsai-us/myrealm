"""Maids: the player's candidates, choosing and naming one, her profile and outfit; admin: outfits, trust."""
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from controller import maid
from core.database import get_db
from dependency.admin import admin
from dependency.line import current_player
from model.maid import Outfit
from model.player import Player

router = APIRouter(prefix="/maid", tags=["maid"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


class ChooseIn(BaseModel):
    candidate_id: uuid.UUID
    name: str = Field(..., max_length=100)                           # the real limit is the setting maid_name_max_len


class WearIn(BaseModel):
    outfit_code: str


@router.get("/candidates")                                           # rolled on the first call
def my_candidates(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.candidates(db, p)


@router.post("/candidates/reroll")                                    # a new set, limited by maid_reroll_max
def reroll(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.reroll(db, p)


@router.post("/choose")                                              # 主從契約: choose + name
def choose(body: ChooseIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.choose(db, p, body.candidate_id, body.name)


@router.get("")                                                      # my maid
def my_maid(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.view(db, maid.mine(db, p))


@router.put("/outfit")
def wear(body: WearIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.wear(db, p, body.outfit_code)


class OutfitIn(BaseModel):
    name: str | None = None
    description: str | None = None
    archetype: str | None = None
    reference_path: str | None = None
    active: bool | None = None
    sort: int | None = None


class GrantOutfitIn(BaseModel):
    outfit_code: str
    wear: bool = False


class TrustIn(BaseModel):
    delta: int
    reason: str


@admin_router.get("/maids")                                          # the shared pool, e.g. ?state=available
def maid_pool(state: str | None = None, limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return maid.pool(db, state, limit)


@admin_router.get("/outfits")
def list_outfits(db: Session = Depends(get_db)) -> list[dict]:
    return [maid.outfit_view(o) for o in db.scalars(select(Outfit).order_by(Outfit.sort, Outfit.code))]


@admin_router.put("/outfits/{code}")
def put_outfit(code: str, body: OutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.outfit_view(maid.put_outfit(db, code, body.model_dump(exclude_unset=True)))


@admin_router.post("/maids/{player_maid_id}/outfits")
def grant_outfit(player_maid_id: uuid.UUID, body: GrantOutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.grant_outfit(db, player_maid_id, body.outfit_code, body.wear)


@admin_router.post("/maids/{player_maid_id}/trust")
def adjust_trust(player_maid_id: uuid.UUID, body: TrustIn, db: Session = Depends(get_db)) -> dict:
    return maid.adjust_trust(db, player_maid_id, body.delta, body.reason)


@admin_router.get("/maids/{player_maid_id}/trust")
def trust_history(player_maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    pm = maid.get_player_maid(db, player_maid_id)
    return {"trust": pm.trust, "history": maid.trust_history(db, pm.id)}
