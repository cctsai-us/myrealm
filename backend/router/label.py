"""Maid labels, admin only (女僕素材 page: make labels, put them on maids; 自訂素材: filter the pick list)."""
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from controller import label
from core.database import get_db
from dependency.admin import admin

router = APIRouter(tags=["label"])                                   # no player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


class NameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: dict[str, str]                                             # {zh_tw, en, ja, zh_cn}


class TagIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maid_ids: list[str]                                              # 0055: 12-letter ids
    label_id: uuid.UUID
    on: bool                                                         # True = put on, False = take off


@admin_router.get("/labels")                                         # every label + how many maids carry it
def labels(db: Session = Depends(get_db)) -> list[dict]:
    return label.all_(db)


@admin_router.post("/labels")                                        # a new label
def add(body: NameIn, db: Session = Depends(get_db)) -> dict:
    return label.add(db, body.name)


@admin_router.put("/labels/{label_id}")                              # rename
def rename(label_id: uuid.UUID, body: NameIn, db: Session = Depends(get_db)) -> dict:
    return label.rename(db, label_id, body.name)


@admin_router.delete("/labels/{label_id}")                           # delete (taken off every maid)
def remove(label_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return label.remove(db, label_id)


@admin_router.post("/maids/labels")                                  # put on / take off the ticked maids
def tag(body: TagIn, db: Session = Depends(get_db)) -> dict:
    return label.tag(db, body.maid_ids, body.label_id, body.on)
