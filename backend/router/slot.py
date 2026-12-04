"""The slot machine, admin side (拉霸機 page). The player routes are in router/player.py: /player/slot, /player/slot/spin."""
from typing import Any                                               # the setup body

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from controller import slot
from core.database import get_db
from dependency.admin import admin

router = APIRouter(tags=["slot"])                                    # no player routes here
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/slot")                                           # the whole setup + exact odds (拉霸機 page)
def admin_get(db: Session = Depends(get_db)) -> dict:
    return slot.admin_view(db)


@admin_router.put("/slot")                                           # save the whole setup (repo file + DB)
def admin_put(data: dict[str, Any] = Body(...), who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return slot.save(db, data, who)


@admin_router.post("/slot/odds")                                     # odds of the setup on the page, not saved
def admin_odds(data: dict[str, Any] = Body(...)) -> dict:            # the whole draft setup, as PUT /slot takes it
    return slot.preview(data)                                        # check + exact odds; no DB, no file


@admin_router.post("/slot/import")                                   # repo global/slot.json -> DB
def admin_import(who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return slot.import_file(db, who)
