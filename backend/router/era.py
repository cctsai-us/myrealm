"""Admin API for eras, sites, events and figures (spec 1-3, 2-1, 2-2, 2-4). PUT by code = the seed's upsert.
Player routes come with the play modules later."""
import uuid                                                          # path ids
from typing import Annotated, Any, Literal, Optional                 # body types

from fastapi import APIRouter, Body, Depends, Path, Query            # routes
from pydantic import BaseModel, Field                                # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import era                                           # the logic
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # X-Admin-Key or Access
from helper.errors import AppError                                   # {"code","message"} errors

router = APIRouter(tags=["era"])                                     # no player routes yet
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only
CODE = r"^[a-z0-9][a-z0-9_]{0,63}$"                                  # honnoji_1582, 04_atago
Text = dict[str, Optional[str]]                                      # {zh, en}
Prefer = Literal["strength", "intelligence", "endurance"]            # 偏好屬性


class Crop(BaseModel):
    x: int = Field(..., ge=0)                                        # left, source px
    y: int = Field(..., ge=0)                                        # top
    w: int = Field(..., gt=0)                                        # width
    h: int = Field(..., gt=0)                                        # height


class EraIn(BaseModel):                                              # eras.json entry / era.json
    no: int = Field(..., ge=1)                                       # appendix order
    region: str = Field(..., max_length=50)                          # japan
    region_zh: str = Field("", max_length=50)                        # 日本
    name: Text                                                       # {zh, en}
    years: str = Field("", max_length=50)                            # as written
    summary: Text = {}                                               # {zh}
    women: Text = {}                                                 # {zh}


class PageIn(BaseModel):                                             # site.json events[].pages[] / admin edit
    no: Optional[int] = None                                         # seed: page number; admin: list order
    kind: Literal["time_place", "history", "thief"]                  # page type
    scene: Optional[str] = Field(None, max_length=200)               # file name
    scene_asset_id: Optional[uuid.UUID] = None                       # picture
    scene_crop: Optional[Crop] = None                                # crop
    figure_ids: list[uuid.UUID] = Field([], max_length=20)           # figures on the page (admin site)
    characters: list[str] = Field([], max_length=20)                 # seed: site.json list; only our figure ids are kept
    narrative: Text = {}                                             # {zh}


class EventIn(BaseModel):                                            # site.json events[]
    no: int = Field(..., ge=1)                                       # 1..5
    title: Text                                                      # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Text = {}                                               # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: list[Text] = Field([], max_length=20)              # maid lines
    pages: list[PageIn] = Field([], max_length=20)                   # swipe pages


class SiteIn(BaseModel):                                             # site.json
    era: dict[str, Any]                                              # {id, zh, year}; id picks the era
    no: int = Field(..., ge=1)                                       # 1..10
    name: Text                                                       # {zh, en}
    date: dict[str, Optional[str]] = {}                              # {calendar, from, to}
    region: str = Field("", max_length=50)                           # thief ethnicity
    summary: Text = {}                                               # {zh}
    letter: Text = {}                                                # {zh}
    clue: Text = {}                                                  # {zh}
    boss: Optional[dict[str, Any]] = None                            # as is
    maids: dict[str, Any] = {}                                       # star5 / star3_4 / star1_2
    thieves: dict[str, Any] = {}                                     # archetypes / outfit_pool
    battle_suits: list[dict[str, Any]] = []                          # maid battle suits
    weapon_pool: list[dict[str, Any]] = []                           # weapons
    special_move_pool: list[dict[str, Any]] = []                     # special moves
    events: list[EventIn] = Field([], max_length=20)                 # 5 in the plan


class SitePatch(BaseModel):
    no: Optional[int] = Field(None, ge=1)                            # order in the era
    name: Optional[Text] = None                                      # {zh, en}
    date: Optional[dict[str, Optional[str]]] = None                  # {calendar, from, to}
    region: Optional[str] = Field(None, max_length=50)               # thief ethnicity
    summary: Optional[Text] = None                                   # {zh}
    letter: Optional[Text] = None                                    # {zh}
    clue: Optional[Text] = None                                      # {zh}
    boss: Optional[dict[str, Any]] = None                            # as is
    maids: Optional[dict[str, Any]] = None                           # rosters
    thieves: Optional[dict[str, Any]] = None                         # thief pools
    battle_suits: Optional[list[dict[str, Any]]] = None              # maid battle suits
    weapon_pool: Optional[list[dict[str, Any]]] = None               # weapons
    special_move_pool: Optional[list[dict[str, Any]]] = None         # special moves
    scene_asset_id: Optional[uuid.UUID] = None                       # 場景插圖
    scene_crop: Optional[Crop] = None                                # crop


class Source(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)            # what it is
    url: Optional[str] = Field(None, max_length=2000)                # link


class Victim(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)             # who
    note: str = Field("", max_length=2000)                           # how


class EventPatch(BaseModel):
    title: Optional[Text] = None                                     # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Optional[Text] = None                                   # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: Optional[list[Text]] = Field(None, max_length=20)  # maid lines
    repair_costs: Optional[list[Annotated[int, Field(ge=0)]]] = Field(None, max_length=20)   # coins per level
    mission_cost: Optional[int] = Field(None, ge=0)                  # 任務經費
    sources: Optional[list[Source]] = Field(None, max_length=50)     # 出處
    verified: Optional[bool] = None                                  # 已查證
    victims: Optional[list[Victim]] = Field(None, max_length=100)    # 受害者


class FigureIn(BaseModel):
    name: Optional[Text] = None                                      # {zh, en, ja}
    title: Optional[Text] = None                                     # 身分
    historical: Optional[dict[str, Any]] = None                      # facts + sources
    design: Optional[dict[str, Any]] = None                          # look + prompt
    reference_images: Optional[list[dict[str, Any]]] = Field(None, max_length=50)   # [{desc, url}]
    full_asset_id: Optional[uuid.UUID] = None                        # full body
    bust_crop: Optional[Crop] = None                                 # chest-up crop


def _set(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)                          # only what was sent; uuids stay uuid


# ---------- eras ----------
@admin_router.get("/eras")
def list_eras(db: Session = Depends(get_db)) -> list[dict]:
    return era.eras(db)


@admin_router.put("/eras/{code}")
def put_era(body: EraIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_era(db, code, body.model_dump())


@admin_router.delete("/eras/{code}")
def delete_era(code: str, db: Session = Depends(get_db)) -> dict:
    era.delete_era(db, code)
    return {"ok": True}


# ---------- sites ----------
@admin_router.get("/sites")
def list_sites(era_code: str | None = Query(None), db: Session = Depends(get_db)) -> list[dict]:
    return era.sites(db, era_code)


@admin_router.put("/sites/{code}")                                   # seed: one site.json
def put_site(body: SiteIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_site(db, code, body.model_dump())


@admin_router.get("/sites/by-id/{site_id}")
def get_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.site(db, site_id)


@admin_router.patch("/sites/by-id/{site_id}")
def patch_site(site_id: uuid.UUID, body: SitePatch, db: Session = Depends(get_db)) -> dict:
    return era.patch_site(db, site_id, _set(body))


@admin_router.post("/sites/by-id/{site_id}/live")
def site_live(site_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return era.set_site_live(db, site_id, live)


@admin_router.delete("/sites/by-id/{site_id}")
def delete_site(site_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    era.delete_site(db, site_id)
    return {"ok": True}


# ---------- events ----------
@admin_router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.get_event(db, event_id)


@admin_router.patch("/events/{event_id}")
def patch_event(event_id: uuid.UUID, body: EventPatch, db: Session = Depends(get_db)) -> dict:
    return era.patch_event(db, event_id, _set(body))


@admin_router.put("/events/{event_id}/pages")
def put_pages(event_id: uuid.UUID, pages: list[PageIn] = Body(..., embed=True, max_length=20),
              db: Session = Depends(get_db)) -> dict:
    return era.put_pages(db, event_id, [p.model_dump() for p in pages])


@admin_router.post("/events/{event_id}/live")
def event_live(event_id: uuid.UUID, live: bool = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return era.set_event_live(db, event_id, live)


# ---------- figures ----------
@admin_router.get("/figures")
def list_figures(db: Session = Depends(get_db)) -> list[dict]:
    return era.figures(db)


@admin_router.post("/figures")
def create_figure(body: FigureIn, db: Session = Depends(get_db)) -> dict:
    if not body.name or not (body.name.get("zh") or "").strip():     # a figure needs at least its Chinese name
        raise AppError(400, "era.no_name", "請填中文名字")
    return era.create_figure(db, _set(body))                         # id made by the server


@admin_router.patch("/figures/{figure_id}")
def patch_figure(figure_id: uuid.UUID, body: FigureIn, db: Session = Depends(get_db)) -> dict:
    return era.patch_figure(db, figure_id, _set(body))


@admin_router.get("/figures/{figure_id}")
def get_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era.get_figure(db, figure_id)


@admin_router.delete("/figures/{figure_id}")
def delete_figure(figure_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    era.delete_figure(db, figure_id)
    return {"ok": True}
