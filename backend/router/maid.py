"""Maids: the player's candidates, choosing and naming one, her profile and outfit; admin: pool, outfits, trust,
uploads and new-outfit renders."""
import base64                                                        # uploaded photo arrives as base64
import binascii                                                      # bad base64
import datetime                                                      # the optional date of POST /maids/global
import uuid                                                          # path / body ids
from typing import Literal                                           # ref_mode values

from fastapi import APIRouter, Depends                               # routes, injection
from fastapi.responses import FileResponse, RedirectResponse         # outfit photo (S3 signed URL or the file)
from pydantic import BaseModel, Field                                # request bodies
from sqlalchemy import select                                        # (list_outfits; moves to MaidRepo in MVC group maid)
from sqlalchemy.orm import Session                                   # type of the injected session

from controller import maid, outfit_render, player                   # maid logic, new-outfit queue, a valid player
from controller import headshot as headshot_ctl                     # owner 12-02: head-shot maids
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
    kind: Literal["uniform", "battle_suit", "casual"] | None = None  # clothing class (0031)
    names: dict[str, str] | None = None                              # {en, ja, zh_tw, zh_cn} (0031)


class GrantOutfitIn(BaseModel):                                      # POST /admin/maids/{id}/outfits
    player_id: uuid.UUID | None = None                               # her player; None: the super player
    outfit_code: str                                                 # which outfit
    wear: bool = False                                               # also put it on


class TrustIn(BaseModel):                                            # POST /admin/maids/{id}/trust
    player_id: uuid.UUID | None = None                               # her player; None: the super player
    delta: int                                                       # + or -
    reason: str                                                      # audit text


class RollIn(BaseModel):                                             # POST /admin/maids/roll
    player_id: uuid.UUID | None = None                               # her player; None: the super player
    seed: int = Field(..., ge=1)                                     # roll_set seed; the same seed gives the same four
    overrides: dict[str, dict[str, str]] = {}                        # archetype -> {trait key: option id}


class UploadIn(BaseModel):                                           # POST /admin/uploads (no multipart package)
    filename: str = Field(..., max_length=200)                       # only its extension is used
    data_b64: str                                                    # the image, base64


class RenderIn(BaseModel):                                           # POST /admin/maids/render
    player_id: uuid.UUID | None = None                               # the maids' player; None: the super player
    maid_ids: list[uuid.UUID]                                        # the ticked rows
    outfit_text: str = Field("", max_length=1000)                    # "new outfit" input
    ref_path: str | None = None                                      # from POST /admin/uploads, if a photo was given
    ref_mode: Literal["strict", "loose"] = "strict"                  # strict: wear the photo as is; loose: its style only
    era: str | None = None                                           # an era code, e.g. honnoji_1582: wear one of its suits
    suit_kind: Literal["normal", "battle_suit"] | None = None        # which pool of that era
    suit_id: str | None = None                                       # e.g. "onna_musha_light"
    outfit_code: str | None = Field(None, max_length=40)             # one game.outfit (Outfits tab): its words + photo (owner 11-29)


class NewMaidsIn(BaseModel):                                         # POST /admin/maids/new
    player_id: uuid.UUID | None = None                               # their player; None: the super player
    sets: int = Field(..., ge=1, le=25)                              # owner: [input] x 4 new maids


@admin_router.post("/maids/roll")                                    # four maids into the pool, right after they are made
def roll_into_pool(body: RollIn, db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no, "image_seed": m.image_seed,
             "look": m.look} for m in maid.add_roll(db, body.seed, body.overrides, player_id=player.get(db, body.player_id, active=True).id)]   # the new maids


@admin_router.post("/uploads")                                       # a uniform photo for a render
def upload(body: UploadIn) -> dict:
    try:
        data = base64.b64decode(body.data_b64, validate=True)        # bytes
    except (binascii.Error, ValueError):                             # not base64
        raise AppError(400, "upload.bad_data", "檔案內容不是 base64")
    return {"ref_path": outfit_render.save_upload(data, body.filename)}   # where it was saved


class GlobalMaidsIn(BaseModel):                                      # POST /admin/maids/global
    count: int = Field(..., ge=1, le=50)                             # how many new maids
    outfit_text: str = Field("", max_length=1000)                    # overwrites her normal outfit in the prompt
    player_id: uuid.UUID | None = None                               # None: the super player
    date: datetime.date | None = None                                # owner 12-01: its season picks the first picture's outfit


@admin_router.post("/maids/global")                                  # maids not in any era, picked from traits
def global_maids(body: GlobalMaidsIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.global_maids(db, body.count, body.outfit_text, body.player_id, body.date)


class HeadshotIn(BaseModel):                                         # the head-shot maid request (owner 12-02)
    photo_path: str = Field(..., max_length=500)                     # ref_path from the uploads route
    player_id: uuid.UUID | None = None                               # as the global maids route; None: the super player


@admin_router.post("/maids/headshot")                                # owner 12-02: a real person's photo -> a new maid with her head
def headshot(body: HeadshotIn, db: Session = Depends(get_db)) -> dict:
    return headshot_ctl.make(db, body.photo_path, body.player_id)    # {maids, queued}


@admin_router.post("/maids/render")                                  # new outfit for the ticked maids
def render(body: RenderIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.enqueue(db, body.maid_ids, body.outfit_text, body.ref_path, body.player_id, body.ref_mode,
                                 body.era, body.suit_kind, body.suit_id, body.outfit_code)   # {queued, skipped}


@admin_router.post("/maids/new")                                     # sets x 4 new maids: into the pool, then a picture each
def new_maids(body: NewMaidsIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.new_maids(db, body.sets, body.player_id)                    # {maids, queued}


class EraMaidsIn(BaseModel):                                         # POST /admin/eras/{code}/maids
    player_id: uuid.UUID | None = None                               # every maid belongs to a player + era; None: the super player
    site: str | None = Field(None, pattern="^[A-Za-z]{8}$")         # site sid: its Events' maids
    event: str | None = Field(None, pattern="^[A-Za-z]{8}$")        # Event sid: its maid
    maid_id: uuid.UUID | None = None                                 # this player's era maid: draw her again


@admin_router.post("/eras/{code}/maids")                            # one player's era maids (era / site / Event), or draw one again
def era_maids(code: str, body: EraMaidsIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.era_maids(db, code, body.player_id, body.site, body.event, body.maid_id)


class TeamIn(BaseModel):                                             # POST /admin/maids/team
    maid_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=8)   # slot order (the layout says how many)
    layout: str = Field(..., max_length=40)                          # global/poses/team_layouts.json code
    turns: list[str | None] | None = None                            # not used any more (owner 11-29: angles come from approved pose pictures)
    player_id: uuid.UUID | None = None                               # None: the super player
    outfit_code: str | None = Field(None, max_length=40)             # everyone in this outfit (owner 11-29); None = any


@admin_router.get("/team-layouts")                                   # layouts and turn choices for the page
def team_layouts() -> dict:
    return outfit_render.team_layouts()                              # codes and names, no prompts


@admin_router.post("/maids/team")                                    # one team picture of the ticked maids
def team(body: TeamIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.team(db, body.maid_ids, body.layout, body.turns, body.player_id, body.outfit_code)   # {queued: job id}


@admin_router.get("/outfits/{code}/maids")                           # who has approved pose pictures in this outfit ('casual' too)
def outfit_maids(code: str, player_id: uuid.UUID | None = None, db: Session = Depends(get_db)) -> list[dict]:
    return outfit_render.outfit_maids(db, code, player_id)           # [{maid_id, variants}]


class PosesIn(BaseModel):                                            # POST /admin/maids/poses
    maid_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=50)   # the ticked maids
    set: str = Field(..., max_length=40)                             # global/poses/pose_sets.json code (stand / fight)
    player_id: uuid.UUID | None = None                               # None: the super player
    outfit_code: str | None = Field(None, max_length=40)             # from her main picture in this outfit; None = newest any
    main: bool = False                                               # owner 11-29: front (yaw 0) only, registered as a new main picture


@admin_router.get("/pose-sets")                                      # pose sets for the page
def pose_sets() -> list[dict]:
    return outfit_render.pose_sets()


@admin_router.post("/maids/poses")                                   # a maid's pose pictures (every yaw of the set), pending
def poses(body: PosesIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.poses(db, body.maid_ids, body.set, body.player_id, body.outfit_code, body.main)   # {queued, skipped}


class JobIds(BaseModel):
    ids: list[str]                                                   # the job ids one click queued


@admin_router.post("/maids/render/status")                           # progress of given jobs: left / ahead / failed
def render_status_of(body: JobIds) -> dict:
    return outfit_render.status_of(body.ids[:500])


@admin_router.get("/maids/render/status")                            # 產圖中: queued / running / failed counts
def render_status() -> dict:
    return outfit_render.status()                                    # counts only, no job details


@admin_router.get("/maids")                                          # the shared pool, e.g. ?state=available
def maid_pool(state: str | None = None, limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return maid.pool(db, state, limit)                               # maids with their state


@admin_router.delete("/maids/{maid_id}")                             # remove one maid (admin only)
def delete_maid(maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return maid.delete(db, maid_id)                                  # 404 / 409 / {"deleted": id}


@admin_router.get("/outfits")                                        # outfit catalog
def list_outfits(db: Session = Depends(get_db)) -> list[dict]:
    return [maid.outfit_view(o) for o in db.scalars(select(Outfit).order_by(Outfit.sort, Outfit.code))]   # (DB here: MVC group maid)


@admin_router.put("/outfits/{code}")                                 # create or edit an outfit
def put_outfit(code: str, body: OutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.outfit_view(maid.put_outfit(db, code, body.model_dump(exclude_unset=True)))   # only sent fields


@admin_router.get("/outfits/{code}/photo")                           # the reference photo (thumbnail on the Outfits tab)
def outfit_photo(code: str, db: Session = Depends(get_db)):
    where = maid.outfit_photo(db, code)
    if isinstance(where, str):                                       # S3: signed URL that expires, so never cache
        return RedirectResponse(where, status_code=302, headers={"Cache-Control": "private, no-store"})
    return FileResponse(where)


@admin_router.delete("/outfits/{code}")                              # delete one outfit (owner 11-29)
def delete_outfit(code: str, db: Session = Depends(get_db)) -> dict:
    return maid.delete_outfit(db, code)                              # 404 / 409 in use / {"deleted": code}


@admin_router.post("/maids/{player_maid_id}/outfits")                # give a maid an outfit
def grant_outfit(player_maid_id: uuid.UUID, body: GrantOutfitIn, db: Session = Depends(get_db)) -> dict:
    return maid.grant_outfit(db, player_maid_id, body.outfit_code, body.wear, body.player_id)   # granted


@admin_router.post("/maids/{player_maid_id}/trust")                  # change trust
def adjust_trust(player_maid_id: uuid.UUID, body: TrustIn, db: Session = Depends(get_db)) -> dict:
    return maid.adjust_trust(db, player_maid_id, body.delta, body.reason, body.player_id)   # new value


@admin_router.get("/maids/{maid_id}/detail")                         # one maid: data, look, outfits, player, pictures
def maid_detail(maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return maid.detail(db, maid_id)


@admin_router.get("/maids/{player_maid_id}/trust")                   # trust history
def trust_history(player_maid_id: uuid.UUID, player_id: uuid.UUID | None = None, db: Session = Depends(get_db)) -> dict:
    pm = maid.get_player_maid(db, player_maid_id, player_id)         # this valid player's maid (None: the super player)                    # the pair
    return {"trust": pm.trust, "history": maid.trust_history(db, pm.id)}   # value + history
