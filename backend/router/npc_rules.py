"""遊戲 › 規則 › NPC (owner 12-03), admin side: the comparison table (read only). The rules save via /admin/settings."""
from fastapi import APIRouter, Depends                               # route
from sqlalchemy.orm import Session                                   # the DB session type (routers only)

from controller import npc_page                                      # the page's logic
from core.database import get_db                                     # one session per request
from dependency.admin import admin                                   # admins only

router = APIRouter(tags=["npc_rules"])                               # no player routes here
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/npc/stats")                                      # era.json means per kind and level, the rule's ranges
def stats(db: Session = Depends(get_db)) -> dict:
    return npc_page.stats(db)
