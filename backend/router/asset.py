"""Assets: approved files for players (no sign-in: <img> cannot send the LINE token); admin: register and review."""
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import asset
from core.database import get_db
from dependency.admin import admin

router = APIRouter(tags=["asset"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/assets/{asset_id}")
def file(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> FileResponse:
    path = asset.file_for_player(db, asset_id)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})   # never changes


class AssetIn(BaseModel):
    kind: str
    path: str
    sha256: str | None = None
    maid_id: uuid.UUID | None = None
    outfit_id: uuid.UUID | None = None
    mansion_id: uuid.UUID | None = None
    model: str
    seed: int | None = None
    prompt: str | None = None
    style: str | None = None
    variant: str | None = None
    width: int | None = None
    height: int | None = None
    gpu_job_id: str | None = None


class ReviewIn(BaseModel):
    note: str | None = None


class UploadIn(BaseModel):
    kind: str                                                        # scene / figure
    filename: str = Field("", max_length=200)                        # original name, kept in origin
    data_b64: str = Field(..., max_length=21 * 1024 * 1024)          # ≈15 MB file as base64


@admin_router.post("/assets/upload")                                 # before /assets/{asset_id}
def upload(body: UploadIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.upload(db, body.kind, body.filename, body.data_b64))


@admin_router.post("/assets")
def register(body: AssetIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.register(db, body.model_dump()))


@admin_router.get("/assets")
def search(status: str | None = Query(None), maid_id: uuid.UUID | None = Query(None),
           mansion_id: uuid.UUID | None = Query(None), outfit_id: uuid.UUID | None = Query(None),
           kind: str | None = Query(None), limit: int = Query(100), db: Session = Depends(get_db)) -> list[dict]:
    return [asset.admin_view(a) for a in asset.search(db, status, maid_id, mansion_id, outfit_id, limit, kind)]


@admin_router.get("/assets/{asset_id}")
def get(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.get(db, asset_id))


@admin_router.get("/assets/{asset_id}/file")
def file_for_admin(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> FileResponse:
    """The file of any asset (pending, approved or rejected) for review on the admin site; players still see approved only."""
    return FileResponse(asset.file_for_admin(db, asset_id))


@admin_router.post("/assets/{asset_id}/approve")
def approve(asset_id: uuid.UUID, body: ReviewIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.review(db, asset_id, "approved", body.note))


@admin_router.post("/assets/{asset_id}/reject")
def reject(asset_id: uuid.UUID, body: ReviewIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.review(db, asset_id, "rejected", body.note))


@admin_router.delete("/assets/{asset_id}")
def delete(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    asset.delete(db, asset_id)
    return {"ok": True}
