"""PBL: my points and badges, leaderboards; admin: point kinds, awarding, badge and leaderboard catalogs."""
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from controller import pbl
from core.database import get_db
from dependency.admin import admin
from dependency.line import current_player
from model.player import Player

router = APIRouter(tags=["pbl"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/me/points")
def my_points(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return pbl.balances(db, p.id)


@router.get("/me/badges")
def my_badges(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"badges": pbl.my_badges(db, p.id)}


@router.get("/leaderboards")
def list_leaderboards(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"leaderboards": [{k: v for k, v in pbl.lb_view(lb).items() if k not in ("active", "size")}
                             for lb in pbl.leaderboards(db, active_only=True)]}


@router.get("/leaderboards/{key}")
def ranking(key: str, period: str = Query("weekly"), period_key: str | None = Query(None),
            p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return pbl.ranking(db, key, period, period_key, p.id)


class PointKindIn(BaseModel):
    name: str | None = None
    note: str | None = None
    active: bool | None = None
    sort: int | None = None


class AwardPointsIn(BaseModel):
    player_id: uuid.UUID
    kind: str
    delta: int
    reason: str
    idem_key: str | None = None


class BadgeIn(BaseModel):
    name: str | None = None
    description: str | None = None
    icon_path: str | None = None
    active: bool | None = None
    sort: int | None = None


class AwardBadgeIn(BaseModel):
    player_id: uuid.UUID
    reason: str | None = None


class LeaderboardIn(BaseModel):
    name: str | None = None
    description: str | None = None
    point_kind: str | None = None
    periods: list[str] | None = None
    tz: str | None = None
    size: int | None = None
    active: bool | None = None
    sort: int | None = None


class SnapshotIn(BaseModel):
    period: str
    period_key: str | None = None


@admin_router.get("/point-kinds")
def list_point_kinds(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.kind_view(k) for k in pbl.point_kinds(db)]


@admin_router.put("/point-kinds/{key}")
def put_point_kind(key: str, body: PointKindIn, db: Session = Depends(get_db)) -> dict:
    return pbl.kind_view(pbl.put_point_kind(db, key, body.model_dump(exclude_unset=True)))


@admin_router.post("/points")
def award_points(body: AwardPointsIn, db: Session = Depends(get_db)) -> dict:
    return pbl.award_points(db, body.player_id, body.kind, body.delta, body.reason, body.idem_key)


@admin_router.get("/players/{player_id}/points")
def player_points(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return pbl.balances(db, player_id)


@admin_router.get("/badges")
def list_badges(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.badge_view(b) for b in pbl.badges(db)]


@admin_router.put("/badges/{key}")
def put_badge(key: str, body: BadgeIn, db: Session = Depends(get_db)) -> dict:
    return pbl.badge_view(pbl.put_badge(db, key, body.model_dump(exclude_unset=True)))


@admin_router.delete("/badges/{key}")
def delete_badge(key: str, db: Session = Depends(get_db)) -> dict:
    pbl.delete_badge(db, key)
    return {"ok": True}


@admin_router.post("/badges/{key}/award")
def award_badge(key: str, body: AwardBadgeIn, db: Session = Depends(get_db)) -> dict:
    return pbl.award_badge(db, body.player_id, key, body.reason, by="admin")


@admin_router.delete("/players/{player_id}/badges/{key}")
def revoke_badge(player_id: uuid.UUID, key: str, db: Session = Depends(get_db)) -> dict:
    pbl.revoke_badge(db, player_id, key)
    return {"ok": True}


@admin_router.get("/leaderboards")
def list_admin_leaderboards(db: Session = Depends(get_db)) -> list[dict]:
    return [pbl.lb_view(lb) for lb in pbl.leaderboards(db)]


@admin_router.put("/leaderboards/{key}")
def put_leaderboard(key: str, body: LeaderboardIn, db: Session = Depends(get_db)) -> dict:
    return pbl.lb_view(pbl.put_leaderboard(db, key, body.model_dump(exclude_unset=True)))


@admin_router.delete("/leaderboards/{key}")
def delete_leaderboard(key: str, db: Session = Depends(get_db)) -> dict:
    pbl.delete_leaderboard(db, key)
    return {"ok": True}


@admin_router.post("/leaderboards/{key}/snapshots")
def snapshot(key: str, body: SnapshotIn, db: Session = Depends(get_db)) -> dict:
    return pbl.snapshot(db, key, body.period, body.period_key)
