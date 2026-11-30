"""Admin API for figure generation (proposal_figure_gen v2). This batch: the catalog import."""
from typing import Any, Optional                                     # body types

from fastapi import APIRouter, Depends                               # routes
from pydantic import BaseModel                                       # body checks
from sqlalchemy.orm import Session                                   # DB session

from controller import catalog                                       # the logic
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # X-Admin-Key or Access

router = APIRouter(tags=["figure"])                                  # no player routes yet
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only


class CatalogIn(BaseModel):                                          # the files, as the seed reads them
    maid_traits: Optional[dict[str, Any]] = None                     # templates/maid/traits.json
    rift_traits: Optional[dict[str, Any]] = None                     # figures/rift/templates/traits.json
    levels: Optional[dict[str, Any]] = None                          # figures/rift/templates/levels.json
    eras: list[dict[str, Any]] = []                                  # eras/*/era.json


@admin_router.post("/catalog/import")
def import_catalog(body: CatalogIn, db: Session = Depends(get_db)) -> dict:
    return catalog.import_all(db, body.model_dump())                 # new / updated / not_in_file / counts
