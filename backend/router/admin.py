"""Admin API (X-Admin-Key = ADMIN_KEY): settings (prompts, fixed replies, limits) and the maid-name word list.
Data is seeded here, not in code. Module-specific admin routes live in router/{maid,mansion,member,pbl,asset}.py."""
from typing import Any

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import maid, setting
from core.database import get_db
from dependency.admin import admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/settings")
def list_settings(db: Session = Depends(get_db)) -> list[dict]:
    return setting.all_views(db)


@router.get("/settings/{key}")
def get_setting(key: str, db: Session = Depends(get_db)) -> dict:
    return setting.one_view(db, key)


@router.put("/settings/{key}")
def put_setting(key: str, value: Any = Body(..., embed=True), note: str | None = Body(None, embed=True),
                db: Session = Depends(get_db)) -> dict:
    return setting.put(db, key, value, note)


@router.delete("/settings/{key}")
def delete_setting(key: str, db: Session = Depends(get_db)) -> dict:
    setting.delete(db, key)
    return {"ok": True}


class WordsIn(BaseModel):
    words: list[str] = Field(..., min_length=1, max_length=1000)
    note: str | None = None


@router.get("/words")
def list_words(db: Session = Depends(get_db)) -> list[dict]:
    return maid.words(db)


@router.post("/words")
def add_words(body: WordsIn, db: Session = Depends(get_db)) -> dict:
    return {"added": maid.add_words(db, body.words, body.note)}


@router.delete("/words/{word}")
def delete_word(word: str, db: Session = Depends(get_db)) -> dict:
    maid.delete_word(db, word)
    return {"ok": True}
