"""PBL: my points and badges, leaderboards; admin: point kinds, awarding, badge and leaderboard catalogs."""
import uuid                                                          # path / body ids

from fastapi import APIRouter, Depends, Query                        # routes, injection, query params
from pydantic import BaseModel                                       # request bodies
from sqlalchemy.orm import Session                                   # type of the injected session only

from controller import pbl                                           # everything goes through the controller
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Cloudflare Access
from dependency.line import current_player                           # LINE token -> player
from model.player import Player                                      # type

router = APIRouter(tags=["pbl"])                                     # player routes
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # /admin/...


@router.get("/player/points")                                        # was /me/points
def my_points(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return pbl.balances(db, p.id)                                    # kind -> balance


@router.get("/player/badges")                                        # was /me/badges
def my_badges(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"badges": pbl.my_badges(db, p.id)}                       # badges I hold


@router.get("/leaderboards")                                         # active boards
def list_leaderboards(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"leaderboards": [{k: v for k, v in pbl.lb_view(lb).items() if k not in ("active", "size")}
                             for lb in pbl.leaderboards(db, active_only=True)]}   # no admin-only fields


@router.get("/leaderboards/{key}")                                   # one board's ranking
def ranking(key: str, period: str = Query("weekly"), period_key: str | None = Query(None),
            p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return pbl.ranking(db, key, period, period_key, p.id)            # top rows + me


class PointKindIn(BaseModel):                                        # PUT /admin/point-kinds/{key}
    name: str | None = None                                          # shown name
    note: str | None = None                                          # for operators
    active: bool | None = None                                       # off: not awardable
    sort: int | None = None                                          # list order


class AwardPointsIn(BaseModel):                                      # POST /admin/points
    player_id: uuid.UUID                                             # to whom
    kind: str                                                        # point kind key
    delta: int                                                       # + or -
    reason: str                                                      # audit text
    idem_key: str | None = None                                      # same key twice = once


class BadgeIn(BaseModel):                                            # PUT /admin/badges/{key}
    name: str | None = None                                          # shown name
    description: str | None = None                                   # shown text
    icon_path: str | None = None                                     # icon file
    active: bool | None = None                                       # off: hidden
    sort: int | None = None                                          # list order


class AwardBadgeIn(BaseModel):                                       # POST /admin/badges/{key}/award
    player_id: uuid.UUID                                             # to whom
    reason: str | None = None                                        # audit text


class LeaderboardIn(BaseModel):                                      # PUT /admin/leaderboards/{key}
    name: str | None = None                                          # shown name
    description: str | None = None                                   # shown text
    point_kind: str | None = None                                    # which points it ranks
    periods: list[str] | None = None                                 # weekly, monthly, all_time ...
    tz: str | None = None                                            # period boundaries' time zone
    size: int | None = None                                          # rows shown
    active: bool | None = None                                       # off: hidden
    sort: int | None = None                                          # list order


class SnapshotIn(BaseModel):                                         # POST /admin/leaderboards/{key}/snapshots
    period: str                                                      # which period
    period_key: str | None = None                                    # which window; None = current


@admin_router.get("/point-kinds")                                    # all point kinds
def list_point_kinds(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.kind_view(k) for k in pbl.point_kinds(db)]           # as shown to operators


@admin_router.put("/point-kinds/{key}")                              # create or edit
def put_point_kind(key: str, body: PointKindIn, db: Session = Depends(get_db)) -> dict:
    return pbl.kind_view(pbl.put_point_kind(db, key, body.model_dump(exclude_unset=True)))   # only sent fields


@admin_router.delete("/point-kinds/{key}")                           # owner 12-01: remove a kind nobody used
def delete_point_kind(key: str, db: Session = Depends(get_db)) -> dict:
    pbl.delete_point_kind(db, key)
    return {"deleted": key}


@admin_router.post("/points")                                        # award or take points
def award_points(body: AwardPointsIn, db: Session = Depends(get_db)) -> dict:
    return pbl.award_points(db, body.player_id, body.kind, body.delta, body.reason, body.idem_key)   # new balance


@admin_router.get("/players/{player_id}/points")                     # one player's balances
def player_points(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return pbl.balances(db, player_id)                               # kind -> balance


@admin_router.get("/badges")                                         # badge catalog
def list_badges(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.badge_view(b) for b in pbl.badges(db)]               # as shown to operators


@admin_router.put("/badges/{key}")                                   # create or edit
def put_badge(key: str, body: BadgeIn, db: Session = Depends(get_db)) -> dict:
    return pbl.badge_view(pbl.put_badge(db, key, body.model_dump(exclude_unset=True)))   # only sent fields


@admin_router.delete("/badges/{key}")                                # remove from catalog
def delete_badge(key: str, db: Session = Depends(get_db)) -> dict:
    pbl.delete_badge(db, key)                                        # controller checks
    return {"ok": True}                                              # done


@admin_router.post("/badges/{key}/award")                            # give a badge
def award_badge(key: str, body: AwardBadgeIn, db: Session = Depends(get_db)) -> dict:
    return pbl.award_badge(db, body.player_id, key, body.reason, by="admin")   # the award


@admin_router.delete("/players/{player_id}/badges/{key}")            # take a badge back
def revoke_badge(player_id: uuid.UUID, key: str, db: Session = Depends(get_db)) -> dict:
    pbl.revoke_badge(db, player_id, key)                             # controller checks
    return {"ok": True}                                              # done


@admin_router.get("/leaderboards")                                   # every board, admin fields too
def list_admin_leaderboards(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.lb_view(lb) for lb in pbl.leaderboards(db)]          # as shown to operators


@admin_router.put("/leaderboards/{key}")                             # create or edit
def put_leaderboard(key: str, body: LeaderboardIn, db: Session = Depends(get_db)) -> dict:
    return pbl.lb_view(pbl.put_leaderboard(db, key, body.model_dump(exclude_unset=True)))   # only sent fields


@admin_router.delete("/leaderboards/{key}")                          # remove a board
def delete_leaderboard(key: str, db: Session = Depends(get_db)) -> dict:
    pbl.delete_leaderboard(db, key)                                  # controller checks
    return {"ok": True}                                              # done


@admin_router.post("/leaderboards/{key}/snapshots")                  # freeze a period's ranking
def snapshot(key: str, body: SnapshotIn, db: Session = Depends(get_db)) -> dict:
    return pbl.snapshot(db, key, body.period, body.period_key)       # the frozen rows
