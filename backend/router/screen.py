"""Game screens for the player apps (web / LINE MINI App and native, owner 11-29): one resolved screen per call.
No sign-in: it is the same for every player (theme and era are given), and <img> URLs are public approved assets."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from controller import screen
from core.database import get_db

router = APIRouter(tags=["screen"])
admin_router = APIRouter()                                           # admin routes live in router/admin.py


@router.get("/screens/{code}")                                       # one screen, resolved for drawing
def get_screen(code: str, lang: str = Query("zh_tw"), era: str | None = Query(None), db: Session = Depends(get_db)) -> dict:
    return screen.resolve(db, code, lang, era)
