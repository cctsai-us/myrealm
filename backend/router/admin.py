"""Admin API (X-Admin-Key = ADMIN_KEY): settings (prompts, fixed replies, limits) and the maid-name word list.
Data is seeded here, not in code. Module-specific admin routes live in router/{maid,mansion,member,pbl,asset}.py."""
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from controller import maid
from core.database import get_db
from dependency.admin import admin
from helper.time import now_ms
from model.chat import Setting

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


def _view(s: Setting) -> dict:
    return {"key": s.key, "value": s.value, "note": s.note, "updated_at": s.updated_at}


@router.get("/settings")
def list_settings(db: Session = Depends(get_db)) -> list[dict]:
    return [_view(s) for s in db.scalars(select(Setting).order_by(Setting.key))]


@router.get("/settings/{key}")
def get_setting(key: str, db: Session = Depends(get_db)) -> dict:
    s = db.get(Setting, key)
    if s is None:
        raise HTTPException(404, detail={"code": "setting.not_found", "message": f"沒有 {key}"})
    return _view(s)


@router.put("/settings/{key}")
def put_setting(key: str, value: Any = Body(..., embed=True), note: str | None = Body(None, embed=True),
                db: Session = Depends(get_db)) -> dict:
    stmt = insert(Setting).values(key=key, value=value, note=note, updated_at=now_ms())
    db.execute(stmt.on_conflict_do_update(index_elements=[Setting.key], set_={"value": value, "note": note, "updated_at": now_ms()}))
    db.commit()
    return get_setting(key, db)


@router.delete("/settings/{key}")
def delete_setting(key: str, db: Session = Depends(get_db)) -> dict:
    s = db.get(Setting, key)
    if s is None:
        raise HTTPException(404, detail={"code": "setting.not_found", "message": f"沒有 {key}"})
    db.delete(s)
    db.commit()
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
