"""Maids, admin: pool, one maid's details, outfits, uploads, renders (owner 12-04 / 0055: the old player chooser,
trust and wear routes were removed with their code; players' maids are served by router/player.py)."""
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

from controller import asset, maid, outfit_render                    # pictures, maid logic, new-outfit queue
from controller import headshot as headshot_ctl                     # owner 12-02: head-shot maids
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Cloudflare Access
from helper.errors import AppError                                   # 400 on bad base64
from model.maid import Outfit                                        # (list_outfits; moves with it)

router = APIRouter(prefix="/maid", tags=["maid"])                    # player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # /admin/...


class OutfitIn(BaseModel):                                           # PUT /admin/outfits/{code}
    name: str | None = None                                          # shown name
    description: str | None = None                                   # shown text
    archetype: str | None = None                                     # one persona only; None = any
    reference_path: str | None = None                                # reference image
    active: bool | None = None                                       # off: hidden
    sort: int | None = None                                          # list order
    kind: Literal["uniform", "battle_suit", "casual"] | None = None  # clothing class (0031)
    names: dict[str, str] | None = None                              # {en, ja, zh_tw, zh_cn} (0031)


class UploadIn(BaseModel):                                           # POST /admin/uploads (no multipart package)
    filename: str = Field(..., max_length=200)                       # only its extension is used
    data_b64: str                                                    # the image, base64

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
    date: datetime.date | None = None                                # owner 12-01: its season picks the first picture's outfit


@admin_router.post("/maids/global")                                  # maids not in any era, picked from traits
def global_maids(body: GlobalMaidsIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.global_maids(db, body.count, body.outfit_text, body.date)   # owner 12-04: no player


class HeadshotIn(BaseModel):                                         # the head-shot maid request (owner 12-02)
    photo_path: str = Field(..., max_length=500)                     # ref_path from the uploads route


@admin_router.post("/maids/headshot")                                # owner 12-02: a real person's photo -> a new maid with her head
def headshot(body: HeadshotIn, db: Session = Depends(get_db)) -> dict:
    return headshot_ctl.make(db, body.photo_path)                    # {maids, queued}

class TeamIn(BaseModel):                                             # POST /admin/maids/team (owner 12-04: any characters)
    ids: list[str] = Field(..., min_length=1, max_length=8)          # slot order: maid / fig / rift ids
    sets: list[str] = Field(..., min_length=1, max_length=8)         # each one's angle set (from /team/characters)
    layout: str = Field(..., max_length=40)                          # global/poses/team_layouts.json code


@admin_router.get("/maids/global/pictures")                          # owner 12-04: non-era maids' pictures, no cap
def global_maid_pictures(db: Session = Depends(get_db)) -> list[dict]:
    return asset.global_maid_pictures(db)


@admin_router.get("/team/characters")                                # owner 12-04: who can be in a team picture
def team_characters(scope: Literal["global", "era"], era: str | None = None,
                    type: Literal["fig", "fig_maid", "reg_maid", "era_maid", "rift"] | None = None,
                    db: Session = Depends(get_db)) -> list[dict]:
    return outfit_render.team_characters(db, scope, era, type)


@admin_router.get("/team-layouts")                                   # layouts and turn choices for the page
def team_layouts() -> dict:
    return outfit_render.team_layouts()                              # codes and names, no prompts


@admin_router.post("/maids/team")                                    # one team picture of the ticked maids
def team(body: TeamIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.team(db, body.ids, body.layout, body.sets)   # {queued: job id}


@admin_router.get("/outfits/{code}/maids")                           # who has approved pose pictures in this outfit ('casual' too)
def outfit_maids(code: str, player_id: uuid.UUID | None = None, db: Session = Depends(get_db)) -> list[dict]:
    return outfit_render.outfit_maids(db, code, player_id)           # [{maid_id, variants}]

class PosesIn(BaseModel):                                            # POST /admin/maids/poses (restored 12-04)
    maid_ids: list[str] = Field(..., min_length=1, max_length=50)    # the ticked maids (maid_id)
    set: str = Field(..., max_length=40)                             # global/poses/pose_sets.json code (stand / fight)
    outfit_code: str | None = Field(None, max_length=40)             # from her main picture in this outfit; None = newest any
    main: bool = False                                               # owner 11-29: front (yaw 0) only, registered as a new main picture


@admin_router.get("/pose-sets")                                      # pose sets for the page
def pose_sets() -> list[dict]:
    return outfit_render.pose_sets()


@admin_router.post("/maids/poses")                                   # a maid's pose pictures (every yaw of the set), pending
def poses(body: PosesIn, db: Session = Depends(get_db)) -> dict:
    return outfit_render.poses(db, body.maid_ids, body.set, body.outfit_code, body.main)   # {queued, skipped}


class JobIds(BaseModel):
    ids: list[str]                                                   # the job ids one click queued


@admin_router.post("/maids/render/status")                           # progress of given jobs: left / ahead / failed
def render_status_of(body: JobIds) -> dict:
    return outfit_render.status_of(body.ids[:500])


@admin_router.post("/maids/render/team-front")                       # owner 12-04: waiting team pictures to the head of the queue
def team_front() -> dict:
    return outfit_render.to_front(["team"])                          # {moved, queued}


@admin_router.get("/maids/render/status")                            # 產圖中: queued / running / failed counts
def render_status() -> dict:
    return outfit_render.status()                                    # counts only, no job details


@admin_router.get("/maids")                                          # the shared pool, e.g. ?state=available
def maid_pool(limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return maid.pool(db, limit)                                      # every maid, newest first


@admin_router.delete("/maids/{maid_id}")                             # remove one maid (admin only)
def delete_maid(maid_id: str, db: Session = Depends(get_db)) -> dict:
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


@admin_router.get("/maids/{maid_id}/detail")                         # one maid: data, look, outfits, player, pictures
def maid_detail(maid_id: str, db: Session = Depends(get_db)) -> dict:
    return maid.detail(db, maid_id)


