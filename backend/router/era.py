"""Admin API for eras, sites, events and figures (spec 1-3, 2-1, 2-2, 2-4). PUT by code = the seed's upsert.
Player routes come with the play modules later."""
import uuid                                                          # path ids
from typing import Annotated, Any, Literal, Optional                 # body types

from fastapi import APIRouter, Body, Depends, Path, Query            # routes
from pydantic import BaseModel, Field                                # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import era, era_figure, era_review                  # the logic; figure pictures (11-30); page / media review (11-29)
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
    kind: Literal["time_place", "history", "rift"]                   # page type
    scene: dict[str, Any] = {}                                       # {source, source_url, license, generated, reference}
    scene_asset_id: Optional[uuid.UUID] = None                       # picture
    scene_crop: Optional[Crop] = None                                # crop
    figure_ids: list[uuid.UUID] = Field([], max_length=20)           # figures on the page (admin site)
    characters: list[str] = Field([], max_length=20)                 # seed: site.json list; only our figure ids are kept
    narrative: Text = {}                                             # {zh, status}


class Source(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)            # what it is
    url: Optional[str] = Field(None, max_length=2000)                # link
    note: Optional[str] = Field(None, max_length=2000)               # what it supports


class Risk(BaseModel):
    text: Text                                                       # {zh, status}: what the maid must prevent
    character_ids: list[str] = Field([], max_length=20)              # figures involved (only our figure ids are kept)


class EventIn(BaseModel):                                            # site.json events[]
    no: int = Field(..., ge=1)                                       # 1..5
    title: Text                                                      # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Text = {}                                               # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: list[Text] = Field([], max_length=20)              # maid lines
    mission_fee: Optional[int] = Field(None, ge=0)                   # 任務經費
    sources: list[Source] = Field([], max_length=50)                 # 出處
    risks: list[Risk] = Field([], max_length=50)                     # 風險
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
    thieves: dict[str, Any] = {}                                     # archetypes_extra (pools are in era.json, 0016)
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
    thieves: Optional[dict[str, Any]] = None                         # archetypes_extra
    scene_asset_id: Optional[uuid.UUID] = None                       # 場景插圖
    scene_crop: Optional[Crop] = None                                # crop


class EventPatch(BaseModel):
    title: Optional[Text] = None                                     # {zh}
    date: Optional[str] = Field(None, max_length=50)                 # 5/27
    altered: Optional[Text] = None                                   # {zh}
    prefer: Optional[Prefer] = None                                  # attribute
    repair_lines: Optional[list[Text]] = Field(None, max_length=20)  # maid lines
    repair_costs: Optional[list[Annotated[int, Field(ge=0)]]] = Field(None, max_length=20)   # coins per level
    mission_fee: Optional[int] = Field(None, ge=0)                   # 任務經費
    sources: Optional[list[Source]] = Field(None, max_length=50)     # 出處
    verified: Optional[bool] = None                                  # 已查證
    risks: Optional[list[Risk]] = Field(None, max_length=50)         # 風險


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


@admin_router.post("/eras/{code}/import")                            # owner 12-02: one era's repo era.json -> DB
def import_era(code: str, db: Session = Depends(get_db)) -> dict:
    return era.import_one(db, code)                                  # {imported, skipped}


@admin_router.put("/eras/{code}")
def put_era(body: EraIn, code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_era(db, code, body.model_dump())


@admin_router.delete("/eras/{code}")
def delete_era(code: str, db: Session = Depends(get_db)) -> dict:
    era.delete_era(db, code)
    return {"ok": True}


@admin_router.put("/eras/{code}/data")                               # one whole era.json, stored as sent
def put_era_data(data: dict[str, Any] = Body(...), code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_data(db, code, data)


@admin_router.get("/eras/{code}/data")                               # read it back
def get_era_data(code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.get_data(db, code)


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


# ---------- review (owner 11-29): every page and media item has a status; a rejected one needs a reason ----------
class ReviewIn(BaseModel):                                           # approve / reject
    status: Literal["pending", "approved", "rejected"]
    note: str = Field("", max_length=1000)                           # the reason (required to reject)


class SceneIn(BaseModel):                                            # a processed scene picture on ai-02
    path: str = Field(..., max_length=1000)                          # under ASSET_ROOT, 1440x2560


@admin_router.post("/eras/{code}/pages/{page_id}/scene")             # register one page's scene picture
def scene_picture(code: str, page_id: str, body: SceneIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.register_scene(db, code, page_id, body.path, who)


@admin_router.put("/eras/{code}/pages/{page_id}/review")             # approve / reject one page
def review_page(code: str, page_id: str, body: ReviewIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.review_page(db, code, page_id, body.status, body.note, who)


@admin_router.put("/eras/{code}/pools/{kind}/{gender}/{part}")       # owner 12-01: one traits_pool list (e.g. rift / male / battle_suit)
def put_pool(code: str, kind: Literal["maid", "rift"], gender: Literal["male", "female"], part: Literal["normal", "battle_suit"],
             items: list[dict[str, Any]] = Body(...), who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.put_pool(db, code, kind, gender, part, items, who)   # one controller call


class NewFigureIn(BaseModel):                                        # owner 12-01: one new era figure (template fields, no id)
    figure: dict[str, Any]                                           # name, role, gender, site_ids, traits


@admin_router.post("/eras/{code}/figures")                           # add one figure to universe.figure
def add_era_figure(code: str, body: NewFigureIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.add_figure(db, code, body.figure, who)         # one controller call


class PublishIn(BaseModel):                                          # owner 11-30: publish / unpublish one Event
    published: bool


class OnIn(BaseModel):                                               # owner 12-04: era publish toggle
    on: bool


@admin_router.put("/eras/{code}/published")                          # owner 12-04: the /eras page toggle
def era_published(code: str, body: OnIn, db: Session = Depends(get_db)) -> dict:
    return era.set_published(db, code, body.on)                      # one controller call


@admin_router.put("/eras/{code}/events/{event_id}/publish")          # publish only when the letter and every scene are approved
def publish_event(code: str, event_id: str, body: PublishIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.publish_event(db, code, event_id, body.published, who)


@admin_router.put("/eras/{code}/media/{asset_id}/review")            # approve / reject one media item
def review_media(code: str, asset_id: str, body: ReviewIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.review_media(db, code, asset_id, body.status, body.note, who)


class RegenIn(BaseModel):                                            # optional body of a regen
    page_ids: Optional[list[str]] = Field(None, max_length=10)       # only these pages (owner 11-29); none = all


@admin_router.post("/eras/{code}/events/{event_id}/regen")           # regen one Event (scene worker)
def regen_event(code: str, event_id: str, body: Optional[RegenIn] = Body(None), who: str = Depends(admin),
                db: Session = Depends(get_db)) -> dict:
    return era_review.regen_event(db, code, event_id, who, body.page_ids if body else None)


@admin_router.get("/eras/{code}/rules")                               # owner 12-05: 費用 page, this era's rules (+ shared when not set)
def era_rules(code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era_review.rules_view(db, code)


@admin_router.put("/eras/{code}/rules/{key}")                         # one rule of one era -> its era.json rules
def put_era_rule(key: str, value: Any = Body(..., embed=True), code: str = Path(..., pattern=CODE), who: str = Depends(admin),
                 db: Session = Depends(get_db)) -> dict:
    return era_review.put_rule(db, code, key, value, who)


@admin_router.patch("/eras/{code}/nodes/{node_id}")                  # change some fields of one site / Event / page
def edit_node(code: str, node_id: str, fields: dict[str, Any] = Body(...), who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.edit_node(db, code, node_id, fields, who)


@admin_router.put("/eras/{code}/screens/{slot}")                     # one per-era screen slot (asset id, "" clears)
def pick_era_screen(code: str, slot: str, asset_id: str = Body("", embed=True), who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.pick_screen(db, code, slot, asset_id, who)


@admin_router.post("/eras/{code}/pages/{page_id}/base")              # register one page's real-photo base picture
def scene_base(code: str, page_id: str, body: SceneIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return era_review.register_base(db, code, page_id, body.path, who)


class FigureRenderIn(BaseModel):                                     # figures of one era to draw (owner 11-30)
    figure_ids: list[str] = Field(..., min_length=1, max_length=20)  # era.json universe.figure ids
    yaws: list[int] | None = None                                    # None = every angle of the stand set
    lora: Literal["head_only", "none"] | None = None                 # None = setting figure_lora
    src_asset_id: uuid.UUID | None = None                            # draw these angles from his chosen picture (owner 11-30)
    as_maid: bool = False                                            # her figure-maid version (figure.maid.traits.normal), variant maid_*
    suit: Literal["normal", "battle_suit"] = "normal"                # which outfit (owner 12-01: battle suit too), variant *bs_*
    pose: str = Field("stand", max_length=40)                        # pose set code: stand / won / lost (owner 12-01)


@admin_router.post("/eras/{code}/figures/render")                    # 3D-controlled pictures of these figures, pending
def figures_render(code: str, body: FigureRenderIn, db: Session = Depends(get_db)) -> dict:
    return era_figure.render(db, code, body.figure_ids, body.yaws, body.lora, body.src_asset_id, body.as_maid, body.suit, body.pose)   # HTTP only


@admin_router.get("/eras/{code}/figures/assets")                     # pictures of many era figures at once (owner 12-01)
def figures_assets(code: str, ids: str = Query(..., max_length=4000), db: Session = Depends(get_db)) -> dict:
    return era_figure.assets(db, code, [i for i in ids.split(",") if i])   # ?ids=a,b,c; HTTP only


class SlotsIn(BaseModel):                                            # POST /admin/eras/{code}/characters/{id}/render
    slots: list[str] = Field(..., min_length=1, max_length=40)       # e.g. ["battle_won_l45"] or ["all"]
    set: Optional[int] = None                                        # era maids / rifts: which of the X sets (owner 11-30)


@admin_router.post("/eras/{code}/characters/{char_id}/render")       # owner 12-01: the backend works out each slot
def character_render(code: str, char_id: str, body: SlotsIn, db: Session = Depends(get_db)) -> dict:
    return era_figure.render_slots(db, code, char_id, body.slots, body.set)   # {queued, skipped}


@admin_router.get("/eras/{code}/characters/assets")                  # owner 12-01: pictures of any era characters by era.json id
def characters_assets(code: str, ids: str = Query(..., max_length=4000), db: Session = Depends(get_db)) -> dict:
    return era_figure.assets(db, code, [i for i in ids.split(",") if i])   # same reply as /figures/assets


@admin_router.delete("/eras/{code}/characters/{char_id}/assets")     # owner 12-01: clear a character's old pictures
def character_drop_assets(code: str, char_id: str, before: int = Query(..., gt=0),
                          include_approved: bool = Query(False), db: Session = Depends(get_db)) -> dict:
    return era_figure.drop_assets(db, code, char_id, before, include_approved)   # {deleted, files, s3}


class FrontIn(BaseModel):                                            # POST /admin/eras/{code}/characters/queue-front
    ids: list[str] = Field(..., min_length=1, max_length=500)        # era.json ids whose waiting jobs go first


@admin_router.post("/eras/{code}/characters/queue-front")            # owner 12-01: maids first
def characters_queue_front(code: str, body: FrontIn) -> dict:
    from controller import outfit_render                             # the queue
    return outfit_render.to_front(body.ids)                          # {moved, queued}


@admin_router.get("/eras/{code}/characters/recent")                  # owner 12-01: latest era character pictures + jobs
def characters_recent(code: str, limit: int = Query(200), db: Session = Depends(get_db)) -> dict:
    return era_figure.recent(db, code, limit)                        # {jobs, pictures}


@admin_router.post("/eras/{code}/characters/queue-drop")             # owner 12-01: take waiting jobs of these characters off
def characters_queue_drop(code: str, body: FrontIn) -> dict:
    from controller import outfit_render                             # the queue
    return outfit_render.drop_queued(body.ids)                       # {dropped, queued}


@admin_router.post("/eras/{code}/characters/assets/{asset_id}/redraw")   # owner 12-01: renders page, 重畫 = new picture + delete old
def character_asset_redraw(code: str, asset_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return era_figure.redraw(db, code, asset_id)                     # {queued, skipped, deleted}
