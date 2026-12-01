"""Admin API (X-Admin-Key = ADMIN_KEY): settings (prompts, fixed replies, limits) and the maid-name word list.
Data is seeded here, not in code. Module-specific admin routes live in router/{maid,mansion,member,pbl,asset}.py."""
import uuid                                                          # player ids (the battle list filter)
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import battle, maid, screen, setting, theme, workflow        # + render workflows, game screens, themes (11-29)
from core.database import get_db
from dependency.admin import admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/me")                                                   # who is signed in (the admin site header)
def me(who: str = Depends(admin)) -> dict:
    return {"email": who}                                            # Access email, "admin-key" for scripts


@router.post("/themes/import")                                       # repo themes/*.json -> settings
def import_themes(db: Session = Depends(get_db)) -> dict:
    return theme.import_all(db)


@router.get("/themes")                                               # every theme + the active one
def list_themes(db: Session = Depends(get_db)) -> dict:
    return theme.all_themes(db)


@router.put("/themes/{code}/assets/{slot}")                          # pick one theme slot ("<screen>.<slot>")
def pick_theme_asset(code: str, slot: str, asset_id: str = Body("", embed=True), db: Session = Depends(get_db)) -> dict:
    return theme.pick(db, code, slot, asset_id)


@router.put("/themes/active")                                        # the theme in use
def set_theme(code: str = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return theme.set_active(db, code)


@router.post("/screens/import")                                      # repo screens/*.json -> settings screen.*
def import_screens(db: Session = Depends(get_db)) -> dict:
    return screen.import_all(db)


@router.get("/screens")                                              # every game screen
def list_screens(db: Session = Depends(get_db)) -> list[dict]:
    return screen.all_screens(db)


@router.get("/screens/{code}")                                       # one screen
def get_screen(code: str, db: Session = Depends(get_db)) -> dict:
    return screen.one(db, code)


@router.put("/screens/{code}")                                       # save one screen (file + DB)
def put_screen(code: str, data: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return screen.save(db, code, data)


@router.post("/workflows/import")                                    # repo workflows/*.json -> settings wf.* / wf_active
def import_workflows(db: Session = Depends(get_db)) -> dict:
    return workflow.import_all(db)


@router.put("/workflows/active/{step}")                              # pick one step's workflow (file + DB)
def choose_workflow(step: str, code: str = Body(..., embed=True), db: Session = Depends(get_db)) -> dict:
    return workflow.choose(db, step, code)


@router.put("/workflows/{code}/config")                              # edit one workflow's config (file + DB), owner 11-29
def workflow_config(code: str, config: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return workflow.save_config(db, code, config)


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


class SimIn(BaseModel):                                              # POST /admin/battle/simulate
    a: dict[str, float]                                              # side A: strength, intelligence, endurance, stamina
    b: dict[str, float]                                              # side B
    prefer: str | None = Field(None, max_length=20)                  # the scene's preferred stat
    n: int = Field(1000, ge=1, le=10000)                             # how many fights


@router.post("/battle/simulate")                                     # the admin 對戰 page's simulator
def battle_simulate(body: SimIn, db: Session = Depends(get_db)) -> dict:
    return battle.admin_simulate(db, body.a, body.b, body.prefer, body.n)


@router.get("/battles")                                              # the admin 對戰 page's list
def battles(limit: int = Query(50, ge=1, le=500), player_id: uuid.UUID | None = Query(None), db: Session = Depends(get_db)) -> list[dict]:
    return battle.admin_list(db, limit, player_id)
