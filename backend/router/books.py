"""遊戲 › 商城 › 帳本 (owner 12-04), admin side: 對帳 of the bank, player and maid books (read only)."""
from fastapi import APIRouter, Depends                               # route
from sqlalchemy.orm import Session                                   # the DB session type (routers only)

from controller import ledger_check                                  # the checks
from core.database import get_db                                     # one session per request
from dependency.admin import admin                                   # admins only

router = APIRouter(tags=["books"])                                   # no player routes here
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/books/check")                                    # totals per kind + whatever does not add up
def check(db: Session = Depends(get_db)) -> dict:
    return ledger_check.check(db)
