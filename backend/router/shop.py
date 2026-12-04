"""商城 (owner 12-03), admin side: items for sale, 帳務 orders. HTTP only: one controller call each."""
import uuid                                                          # item ids in the path
from typing import Any, Optional                                     # body, filter

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from controller import shop
from core.database import get_db
from dependency.admin import admin

router = APIRouter(tags=["shop"])                                    # player routes come with the payment step (not yet)
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/shop/items")                                     # 遊戲 › 商城: every item
def items(db: Session = Depends(get_db)) -> list[dict]:
    return shop.items(db)


@admin_router.post("/shop/items")                                    # a new item
def add(data: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return shop.save(db, data)


@admin_router.put("/shop/items/{item_id}")                           # edit one item
def edit(item_id: uuid.UUID, data: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return shop.save(db, data, item_id)


@admin_router.get("/shop/orders")                                    # 遊戲 › 商城 › 帳務
def orders(status: Optional[str] = None, page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=200),
           db: Session = Depends(get_db)) -> dict:
    return shop.orders(db, status, page, size)
