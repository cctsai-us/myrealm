"""經費 (owner 12-03), admin side: the 費用 page's grids for formulas typed but not saved."""
from typing import Any                                               # the draft rules

from fastapi import APIRouter, Body, Depends                         # route + body
from sqlalchemy.orm import Session                                   # the DB session type (routers only)

from controller import fees_page                                     # the page's logic (reads settings)
from core.database import get_db                                     # one session per request
from dependency.admin import admin                                   # admins only (as every admin router)

router = APIRouter(tags=["fees"])                                    # no player routes here
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.post("/fees/preview")                                  # grids of a draft; nothing saved
def preview(body: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return fees_page.preview(db, body)                               # {event|attack|raid: rows x cols}


@admin_router.get("/fees/eras")                                      # ① the events' fees per era (read only)
def eras(db: Session = Depends(get_db)) -> list[dict]:
    return fees_page.era_fees(db)                                    # [{code, name, n, min, avg, max}]


@admin_router.get("/fees/eras/{code}")                               # one era's events and their fees (read; saved via /eras/{code}/nodes)
def era_events(code: str, db: Session = Depends(get_db)) -> list[dict]:
    return fees_page.era_events(db, code)                            # [{site, id, title, status, mission_fee}]
