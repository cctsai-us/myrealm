"""Maids: the player's candidates, choosing and naming one, her profile and outfit; admin: pool, outfits, trust,
uploads and new-outfit renders."""
import base64                                                        # uploaded photo arrives as base64
import binascii                                                      # bad base64
import uuid                                                          # path / body ids

from fastapi import APIRouter, Depends                               # routes, injection
from pydantic import BaseModel, Field                                # request bodies
from sqlalchemy import select                                        # (list_outfits; moves to MaidRepo in MVC group maid)
from sqlalchemy.orm import Session                                   # type of the injected session

from controller import maid, outfit_render                           # maid logic, new-outfit queue
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Cloudflare Access
from dependency.line import current_player                           # LINE token -> player
from helper.errors import AppError                                   # 400 on bad base64
from model.maid import Outfit                                        # (list_outfits; moves with it)
from model.player import Player                                      # type

router = APIRouter(prefix="/maid", tags=["maid"])                    # player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # /admin/...


class ChooseIn(BaseModel):                                           # POST /maid/choose
    candidate_id: uuid.UUID                                          # which candidate
    name: str = Field(..., max_length=100)                           # the real limit is the setting maid_name_max_len


class WearIn(BaseModel):                                             # PUT /maid/outfit
    outfit_code: str                                                 # which outfit


@router.get("/candidates")                                           # rolled on the first call
def my_candidates(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.candidates(db, p)                                    # four candidates


@router.post("/candidates/reroll")                                    # a new set, limited by maid_reroll_max
def reroll(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.reroll(db, p)                                        # a new four


@router.post("/choose")                                              # 主從契約: choose + name
def choose(body: ChooseIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.choose(db, p, body.candidate_id, body.name)          # my maid


@router.get("")                                                      # my maid
def my_maid(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.view(db, maid.mine(db, p))                           # her profile


@router.put("/outfit")                                               # wear an owned outfit
def wear(body: WearIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid.wear(db, p, body.outfit_code)                        # now wearing


class OutfitIn(BaseModel):                                           # PUT /admin/outfits/{code}
    name: str | None = None                                          # shown name
    description: str | None = None                                   # shown text
    archetype: str | None = None                                     # one persona only; None = any
    reference_path: str | None = None                                # reference image
    active: bool | None = None                                       # off: hidden
    sort: int | None = None                                          # list order


class GrantOutfitIn(BaseModel):                                      # POST /admin/maids/{id}/outfits
    outfit_code: str                                                 # which outfit
    wear: bool = False                                               # also put it on


class TrustIn(BaseModel):                                            # POST /admin/maids/{id}/trust
    delta: int                                                       # + or -
    reason: str                                                      # audit text


class RollIn(BaseModel):                                             # POST /admin/maids/roll
    seed: int = Field(..., ge=1)                                     # roll_set seed; the same seed gives the same four
    overrides: dict[str, dict[str, str]] = {}                        # archetype -> {trait key: option id}


class UploadIn(BaseModel):                                           # POST /admin/uploads (no multipart package)
    filename: str = Field(..., max_length=200)                       # only its extension is used
    data_b64: str                                                    # the image, base64


class RenderIn(BaseModel):                                           # POST /admin/maids/render
    maid_ids: list[uuid.UUID]                                        # the ticked rows
    outfit_text: str = Field("", max_length=1000)                    # "new outfit" input
    ref_path: str | None = None                                      # from POST /admin/uploads, if a photo was given


class NewMaidsIn(BaseModel):                                         # POST /admin/maids/new
    sets: int = Field(..., ge=1, le=25)                              # owner: [input] x 4 new maids


@admin_router.post("/maids/roll")                                    # four maids into the pool, right after they are made
def roll_into_pool(body: RollIn, db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no, "image_seed": m.image_seed,
             "look": m.look} for m in maid.add_roll(db, body.seed, body.overrides)]   # the new maids


@admin_router.post("/uploads")                                       # a uniform photo for a render
def upload(body: UploadIn) -> dict:
    try:
        data = base64.b64decode(body.data_b64, validate=True)        # bytes
    except (binascii.Error, ValueError):                             # not base64
        raise AppError(400, "upload.bad_data", "檔案內容不是 base64")
    return {"ref_path": outfit_render.save_upload(data, body.filename)}   # where it was saved


@admin_router.post("/maids/render")                                  # new outfit for the ticked maids
def render(body: RenderIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.enqueue(db, body.maid_ids, body.outfit_text, body.ref_path)   # {queued, skipped}


@admin_router.post("/maids/new")                                     # sets x 4 new maids: into the pool, then a picture each
def new_maids(body: NewMaidsIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.new_maids(db, body.sets)                    # {maids, queued}


@admin_router.get("/maids/render/status")                            # 產圖中: queued / running / failed counts
def render_status() -> dict:
    return outfit_render.status()                                    # counts only, no job details


@admin_router.get("/maids")                                          # the shared pool, e.g. ?state=available
def maid_pool(state: str | None = None, limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return maid.pool(db, state, limit)                               # maids with their state


@admin_router.get("/outfits")                                        # outfit catalog
def list_outfits(db: Session = Depends(get_db)) -> list[dict]:
    return [maid.outfit_view(o) for o in db.scalars(select(Outfit).order_by(Outfit.sort, Outfit.code))]   # (DB here: MVC group maid)


@admin_router.put("/outfits/{code}")                                 # create or edit an outfit
def put_outfit(code: str, body: OutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.outfit_view(maid.put_outfit(db, code, body.model_dump(exclude_unset=True)))   # only sent fields


@admin_router.post("/maids/{player_maid_id}/outfits")                # give a maid an outfit
def grant_outfit(player_maid_id: uuid.UUID, body: GrantOutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.grant_outfit(db, player_maid_id, body.outfit_code, body.wear)   # granted


@admin_router.post("/maids/{player_maid_id}/trust")                  # change trust
def adjust_trust(player_maid_id: uuid.UUID, body: TrustIn, db: Session = Depends(get_db)) -> dict:
    return maid.adjust_trust(db, player_maid_id, body.delta, body.reason)   # new value


@admin_router.get("/maids/{player_maid_id}/trust")                   # trust history
def trust_history(player_maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    pm = maid.get_player_maid(db, player_maid_id)                    # the pair
    return {"trust": pm.trust, "history": maid.trust_history(db, pm.id)}   # value + history
