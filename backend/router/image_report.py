"""Admin: the image-generation reports (owner 12-04, 系統 › 報表 › 產圖). HTTP only -> one controller call."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controller import image_report
from core.database import get_db
from dependency.admin import admin

router = APIRouter(prefix="/image-report", tags=["image-report"])    # no player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/reports/image-gen")                              # eras that have reports
def eras(db: Session = Depends(get_db)) -> list[str]:
    return image_report.eras(db)


@admin_router.get("/reports/image-gen/{era}")                        # one era's report names, newest first
def runs(era: str, db: Session = Depends(get_db)) -> list[str]:
    return image_report.runs(db, era)


@admin_router.get("/reports/image-gen/{era}/reviews")                # owner 12-04: every review in the kept reports (本輪)
def reviews(era: str, db: Session = Depends(get_db)) -> list[dict]:
    return image_report.reviews(db, era)


@admin_router.get("/reports/image-gen/{era}/{name}")                 # one report ('latest' = newest)
def view(era: str, name: str, db: Session = Depends(get_db)) -> dict:
    return image_report.view(db, era, name)
