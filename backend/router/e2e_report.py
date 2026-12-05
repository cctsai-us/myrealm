"""Admin: the e2e / sim test reports (owner 12-03, 對戰 › 測試 › 測試報告)."""
from typing import Literal                                           # who

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse                           # screenshots
from pydantic import BaseModel, Field                                # the reply body
from sqlalchemy.orm import Session

from controller import e2e_report
from core.database import get_db
from dependency.admin import admin

router = APIRouter(prefix="/e2e", tags=["e2e"])                      # no player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@admin_router.get("/e2e/runs")                                       # every run, newest first
def runs(db: Session = Depends(get_db)) -> list[dict]:
    return e2e_report.runs(db)


@admin_router.get("/e2e/runs/{run}")                                 # one run's report
def view(run: str, db: Session = Depends(get_db)) -> dict:
    return e2e_report.view(db, run)


@admin_router.get("/e2e/runs/{run}/shots/{name:path}")               # a screenshot (file.png or <player>/file.png)
def shot(run: str, name: str, db: Session = Depends(get_db)) -> FileResponse:
    return FileResponse(e2e_report.shot(db, run, name))


@admin_router.delete("/e2e/runs/{run}")                              # delete the whole run
def delete(run: str, db: Session = Depends(get_db)) -> dict:
    return e2e_report.delete(db, run)


class ReplyIn(BaseModel):                                            # POST /admin/e2e/runs/{run}/replies
    issue: str = Field(..., min_length=1, max_length=300)            # the issue key (view: issues[].key)
    who: Literal["owner", "claude"]                                  # the page sends owner; Claude sends claude
    text: str = Field(..., min_length=1, max_length=4000)            # the reply


@admin_router.post("/e2e/runs/{run}/replies")                        # a reply under one issue
def reply(run: str, body: ReplyIn, db: Session = Depends(get_db)) -> dict:
    return e2e_report.reply(db, run, body.issue, body.who, body.text)


class MinutesIn(BaseModel):                                          # PUT /admin/e2e/runs/{run}/minutes
    minutes: float = Field(..., gt=0, le=1440)                       # how long the 模擬玩家 played


@admin_router.put("/e2e/runs/{run}/minutes")                         # owner 12-04: type it on the report page
def set_minutes(run: str, body: MinutesIn, db: Session = Depends(get_db)) -> dict:
    return e2e_report.set_minutes(db, run, body.minutes)
