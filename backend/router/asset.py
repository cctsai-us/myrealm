"""Assets: approved files for players (no sign-in: <img> cannot send the LINE token); admin: register and review.
A file in S3 is answered with a redirect to a short-lived CloudFront signed URL; a file only on ai-02 is sent as is."""
import uuid
from typing import Literal                                           # outfit_kind values

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import asset
from core.database import get_db
from dependency.admin import admin

router = APIRouter(tags=["asset"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/assets/{asset_id}")
def file(asset_id: uuid.UUID, w: int | None = Query(None, ge=0, le=4096), db: Session = Depends(get_db)):
    return _send(asset.file_for_player(db, asset_id, w))             # w=0: the original; none: the default width (owner 12-01)


@router.get("/assets/{asset_id}/crop")                               # owner 12-02: 出擊準備 frame (upper) / carousel (head)
def crop(asset_id: uuid.UUID, part: Literal["upper", "head"] = Query(...), size: int = Query(1024, ge=64, le=1024),
         db: Session = Depends(get_db)):
    return Response(asset.crop(db, asset_id, part, size), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})   # an approved picture never changes


def _send(where):
    if isinstance(where, str):                                       # in S3: the same URL until its window ends (owner 12-01)
        return RedirectResponse(where, status_code=302, headers={"Cache-Control": f"private, max-age={asset.url_cache_s()}"})
    return FileResponse(where, headers={"Cache-Control": "public, max-age=31536000, immutable"})   # never changes


class AssetIn(BaseModel):
    kind: str
    path: str
    sha256: str | None = None
    maid_id: str | None = None                                       # 0055: her 12-letter id
    outfit_id: uuid.UUID | None = None
    mansion_id: uuid.UUID | None = None
    model: str
    seed: int | None = None
    prompt: str | None = None
    style: str | None = None
    variant: str | None = None
    outfit_kind: Literal["casual", "uniform", "battle_suit"] | None = None   # clothing class (0032)
    outfit_code: str | None = Field(None, max_length=40)             # the outfit she wears (0033)
    figure_code: str | None = Field(None, pattern=r"^[A-Za-z]{12}$")   # kind figure: the era.json figure id (0034)
    width: int | None = None
    height: int | None = None
    gpu_job_id: str | None = None
    team: dict | None = None                                         # kind team: {character_ids, layout} (0026, 0060)
    pool: dict | None = None                                         # kind media: {folder, source} (owner 12-03: landmarks/<metro>)


class ReviewIn(BaseModel):
    note: str | None = None


class UploadIn(BaseModel):
    kind: str                                                        # scene / figure
    filename: str = Field("", max_length=200)                        # original name, kept in origin
    data_b64: str = Field(..., max_length=21 * 1024 * 1024)          # ≈15 MB file as base64


@admin_router.get("/media/folders")                                   # media pool folders + counts
def media_folders(db: Session = Depends(get_db)) -> list[dict]:
    return asset.pool_folders(db)


@admin_router.get("/media")                                          # media pool items
def media_list(folder: str | None = Query(None), kind: str | None = Query(None), q: str | None = Query(None),
               limit: int = Query(200), offset: int = Query(0), db: Session = Depends(get_db)) -> list[dict]:
    return asset.pool_list(db, folder, kind, q, limit, offset)


@admin_router.post("/media/sync/meshy")                              # start pulling the latest Meshy tasks (files only)
def media_sync_meshy() -> dict:
    return asset.meshy_sync_start()


@admin_router.get("/media/sync/meshy")                               # how the sync is going: running / new / error
def media_sync_meshy_status() -> dict:
    return asset.meshy_sync_status()


@admin_router.post("/media/import/meshy")                            # ASSET_ROOT/meshy -> pool folder "meshy"
def media_import_meshy(db: Session = Depends(get_db)) -> dict:
    return asset.pool_import_meshy(db)


@admin_router.post("/assets/upload")                                 # before /assets/{asset_id}
def upload(body: UploadIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.upload(db, body.kind, body.filename, body.data_b64))


@admin_router.post("/assets")
def register(body: AssetIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.register(db, body.model_dump()))


@admin_router.get("/assets")
def search(status: str | None = Query(None), maid_id: str | None = Query(None),
           mansion_id: uuid.UUID | None = Query(None), outfit_id: uuid.UUID | None = Query(None),
           kind: str | None = Query(None), limit: int = Query(100), db: Session = Depends(get_db)) -> list[dict]:
    return [asset.admin_view(a) for a in asset.search(db, status, maid_id, mansion_id, outfit_id, limit, kind)]


@admin_router.post("/assets/sync-s3")                                # before /assets/{asset_id}: backfill to S3
def sync_s3(limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)) -> dict:
    return asset.sync_s3(db, limit)


@admin_router.post("/assets/opaque-boxes")                           # before /assets/{asset_id}: measure figure pictures (0070 backfill)
def opaque_boxes(limit: int = Query(200, ge=1, le=1000), db: Session = Depends(get_db)) -> dict:
    return asset.fill_opaque_boxes(db, limit)


@admin_router.get("/assets/{asset_id}")
def get(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.get(db, asset_id))


@admin_router.get("/assets/{asset_id}/thumb")                       # owner 12-01: a few KB for the admin lists; the file only when opened
def thumb_for_admin(asset_id: uuid.UUID, size: int = Query(160), crop: str = Query("fit"), db: Session = Depends(get_db)):
    return Response(asset.thumb(db, asset_id, size, crop), media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=604800"})   # pixels never change


@admin_router.get("/assets/{asset_id}/file")
def file_for_admin(asset_id: uuid.UUID, db: Session = Depends(get_db)):
    """The file of any asset (pending, approved or rejected) for review on the admin site; players still see approved only."""
    return _send(asset.file_for_admin(db, asset_id))


class OutfitKindIn(BaseModel):                                       # PUT /admin/assets/{id}/outfit-kind
    outfit_kind: Literal["casual", "uniform", "battle_suit"] | None   # None = not known


@admin_router.put("/assets/{asset_id}/outfit-kind")                  # tag her clothes on one picture (0032)
def set_outfit_kind(asset_id: uuid.UUID, body: OutfitKindIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.set_outfit_kind(db, asset_id, body.outfit_kind))


class OutfitCodeIn(BaseModel):                                       # PUT /admin/assets/{id}/outfit-code
    outfit_code: str | None = Field(None, max_length=40)             # None = not known


@admin_router.put("/assets/{asset_id}/outfit-code")                  # tag the outfit she wears on one picture (0033)
def set_outfit_code(asset_id: uuid.UUID, body: OutfitCodeIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.set_outfit_code(db, asset_id, body.outfit_code))


@admin_router.post("/assets/{asset_id}/approve")
def approve(asset_id: uuid.UUID, body: ReviewIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.review(db, asset_id, "approved", body.note))


@admin_router.post("/assets/{asset_id}/reject")
def reject(asset_id: uuid.UUID, body: ReviewIn, db: Session = Depends(get_db)) -> dict:
    return asset.admin_view(asset.review(db, asset_id, "rejected", body.note))


@admin_router.delete("/assets/sets")                                 # owner 12-04: delete every picture of sets other than keep
def delete_sets(keep: int = Query(1, ge=1), db: Session = Depends(get_db)) -> dict:
    return asset.delete_sets(db, keep)


@admin_router.delete("/assets/{asset_id}")
def delete(asset_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    asset.delete(db, asset_id)
    return {"ok": True}
