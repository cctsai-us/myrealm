"""The signed-in player: profile and preferences, consents, behavior events; admin: one player, status."""
import uuid                                                          # path ids
from typing import Any                                               # event detail

from fastapi import APIRouter, Depends, Header, Path, Query, WebSocket                # routes, injection, headers, query params
from pydantic import BaseModel, Field                                # request bodies
from sqlalchemy.orm import Session                                   # type of the injected session only

from controller import battle, commerce, district, friend, stars, letter, live, maid_assign, maid_life, maid_log, pbl, player, raid, slot, sortie, tester_login, world                # everything goes through the controllers
from core.database import get_db                                     # session per request
from dependency.admin import admin                                   # admin key / Cloudflare Access
from dependency.line import current_player                           # LINE token -> player
from helper.errors import AppError                                   # 400 on nulls
from model.player import Player                                      # type

router = APIRouter(prefix="/player", tags=["player"])                # /api/v1/player...
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # /api/v1/admin/players...


class PlayerIn(BaseModel):                                           # PATCH /player
    locale: str | None = None                                        # BCP 47
    notify_push: bool | None = None                                  # maid may push
    quiet_from_min: int | None = None                                # quiet hours start, minute of the day
    quiet_to_min: int | None = None                                  # quiet hours end, minute of the day


class ConsentIn(BaseModel):                                          # POST /player/consents
    kind: str                                                        # terms, privacy ...
    version: str                                                     # version agreed to
    granted: bool                                                    # false = withdrawn


class EventIn(BaseModel):                                            # one behavior event
    kind: str                                                        # page_view ...
    detail: dict[str, Any] = Field(default_factory=dict)             # small facts


class EventsIn(BaseModel):                                           # POST /player/events
    events: list[EventIn]                                            # one batch


class AdminPlayerIn(BaseModel):                                      # PATCH /admin/players/{id}
    status: str                                                      # active / suspended / left


@router.get("")                                                      # who am I (signs in on first call)
def me(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return player.view(db, p)                                        # profile + preferences + consents


@router.patch("")                                                    # my preferences
def update_me(body: PlayerIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    changes = body.model_dump(exclude_unset=True)                    # only what was sent
    if changes.get("locale", "") is None or changes.get("notify_push", False) is None:   # explicit null
        raise AppError(400, "player.null", "locale、notify_push 不可為空")
    return player.view(db, player.update(db, p, changes))           # saved, shown


@router.post("/consents")                                            # agree / withdraw
def consent(body: ConsentIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"consents": player.add_consent(db, p, body.kind, body.version, body.granted)}   # the new state


class SpinIn(BaseModel):                                             # POST /player/slot/spin
    model_config = {"extra": "forbid"}                               # nothing but bet and spin_id
    bet: int = Field(..., ge=1, le=1000)                             # spins used (one of the slot's bets)
    spin_id: str = Field(..., min_length=36, max_length=36)          # a uuid made by the app: retries are safe


@router.get("/slot")                                                 # the slot: balances, next spin, bets, published odds
def slot_state(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return slot.player_state(db, p)


@router.get("/alerts")                                               # 即時訊息 on the slot (owner 11-29): attacks on you, your attacks that ended
def alerts(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return sortie.alerts(db, p)


@router.get("/sortie")                                               # 出擊準備: maids to send (picture, name, strength, endurance)
def sortie_maids(era: str | None = Query(None, max_length=64), event: str | None = Query(None, max_length=32),
                 rift: str | None = Query(None, max_length=32),     # owner 12-05: page 3's rift = the VS rift
                 level: int | None = Query(None, ge=1, le=99),      # owner 12-05: page 3's drawn level
                 p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return sortie.maids(db, p, era, event, rift, level)                     # era + event: that event's sortie (from its scene)


class BattleIn(BaseModel):                                           # POST /player/battle: Go!
    maid: str = Field(..., max_length=64)                            # the maid sent (uuid)
    era: str | None = Field(None, max_length=64)                     # the event's era (None: from the slot)
    event: str | None = Field(None, max_length=32)                   # era.json event id
    preview: str | None = Field(None, max_length=64)                 # owner 12-05: the Attack pop-up's draw (POST /battle/preview)
    rift_id: str | None = Field(None, max_length=32)                 # owner 12-05: page 3's rift = the VS rift
    rift_level: int | None = Field(None, ge=1, le=99)                # owner 12-05: page 3's drawn level


class PreviewIn(BaseModel):                                          # POST /player/battle/preview: Go! on the Attack screen
    maid: str = Field(..., max_length=64)                            # the maid to send


class OpenIn(BaseModel):                                             # POST /player/battle/{id}/open
    i: int = Field(..., ge=0, le=9)                                  # which bundle


@router.post("/battle/preview")                                      # owner 12-05: Attack's Go!: the foe + payout + fee pop-up, nothing paid
def preview_battle(body: PreviewIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.attack_preview(db, p, body.maid)


@router.post("/battle")                                              # Go! / Attack!: pay, decide, store (owner 12-01)
def start_battle(body: BattleIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.start(db, p, body.maid, body.era, body.event, body.preview, body.rift_id, body.rift_level)


@router.get("/maps/current")                                         # 我的莊園 (owner 12-04): before {country}, else it matches
def world_current(db: Session = Depends(get_db), _: Player = Depends(current_player)) -> dict:
    return world.first(db)                                           # the first map


@router.get("/maps/{country}")                                       # 我的莊園 first screen: the country map
def world_map(country: str, db: Session = Depends(get_db), _: Player = Depends(current_player)) -> dict:
    return world.get(db, country)                                    # picture, points, districts


@router.get("/stars")                                                # real stars for the 3D sky (owner 12-04 "B"); the app asks once
def stars_get(p: Player = Depends(current_player)) -> dict:
    return {"stars": stars.get()}                                    # [] = not imported yet


@router.get("/districts/current")                                    # 我的莊園 menu (owner 12-04): before {district_id}, else it matches
def district_current(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return district.first(db)                                        # the first district


@router.get("/districts/{district_id}/weather")                      # live weather only (owner 12-04 "every 30min")
def district_weather(district_id: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return district.weather_of(db, district_id)                      # {"weather": {...} | null}


@router.get("/commerce/{cid}/buildings")                             # 商業區 buildings (owner 12-05): drawn after the streets + landmarks
def commerce_buildings(cid: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"buildings": commerce.for_player(db, cid)}           # + x, z (metres around the center)


@router.get("/districts/{district_id}")                              # 商業區 3D (owner 12-04): the district + its rules
def district_get(district_id: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return district.get(db, district_id)                             # signed-in players only, as every /player call


@router.get("/battle/current")                                       # the running fight, or the ended one to show
def current_battle(kind: str = Query("attack", pattern="^(attack|raid)$"), p: Player = Depends(current_player),
                   db: Session = Depends(get_db)) -> dict:
    return {"battle": battle.current(db, p, kind)}                   # {"battle": null} when there is none; raid: its clock only


@router.post("/battle/{battle_id}/skip")                             # pay gems: finish now
def skip_battle(battle_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.skip(db, p, battle_id)


@router.post("/battle/{battle_id}/open")                             # open one bundle
def open_bundle(battle_id: uuid.UUID, body: OpenIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.open_bundle(db, p, battle_id, body.i)


@router.post("/battle/{battle_id}/claim")                            # 領取 (owner 12-02): coins + gems into the wallet, before the deadline
def claim_battle(battle_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.claim(db, p, battle_id)


@router.get("/battles/unclaimed")                                    # 我的戰場 (owner 12-02): rewards and bundles still waiting
def unclaimed_battles(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return battle.unclaimed(db, p)


class RaidIn(BaseModel):                                             # POST /player/raid
    maid: str = Field(..., max_length=64)                            # the maid sent; the game picks the victim (owner 12-02)


@router.post("/raid")                                                # 搜寶 (owner 12-02): like a sortie, no fight, never lost
def start_raid(body: RaidIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return raid.start(db, p, body.maid)


class FriendIn(BaseModel):                                           # POST /player/friends
    player: str | None = Field(None, max_length=64)                  # ＋好友: the player met in the game
    code: str | None = Field(None, max_length=32)                    # or the 好友碼 typed in


@router.get("/friends")                                              # 好友頁 (owner 12-02)
def friends(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return friend.page(db, p)


@router.post("/friends")                                             # ＋好友 / 好友碼
def friend_request(body: FriendIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return friend.request(db, p, body.player, body.code)


@router.post("/friends/{row_id}/accept")                             # 接受
def friend_accept(row_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return friend.accept(db, p, row_id)


@router.post("/friends/{row_id}/decline")                            # 拒絕
def friend_decline(row_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return friend.decline(db, p, row_id)


@router.delete("/friends/{row_id}")                                  # 刪除好友 / 收回邀請
def friend_remove(row_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return friend.remove(db, p, row_id)


@router.post("/live/ticket")                                         # 即時推播: a one-time ticket for the socket (owner 12-02)
def live_ticket(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return live.ticket(db, p)


@router.websocket("/live")                                           # 即時推播: WS /api/v1/player/live?ticket=...
async def live_socket(ws: WebSocket, ticket: str = Query("", max_length=64)) -> None:
    await live.serve(ws, ticket)


@router.get("/maids")                                                # 我的女僕 + open offers (owner 12-01)
def my_maids(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.my_page(db, p)


@router.post("/offers/{offer_id}/accept")                            # hire her
def offer_accept(offer_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.accept(db, p, offer_id)


@router.post("/offers/{offer_id}/decline")                           # 不用了
def offer_decline(offer_id: uuid.UUID, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.decline(db, p, offer_id)


@router.get("/maids/{maid_id}/pictures")                             # owner 12-05: her approved pictures (the carousel)
def maid_pictures(maid_id: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.pictures(db, p, maid_id)


class TrainIn(BaseModel):                                            # owner 12-05: a class is for one stat
    stat: str = Field(..., max_length=16)                            # strength / intelligence / endurance


@router.post("/maids/{maid_id}/train")                               # pay, she goes to class
def maid_train(maid_id: str, body: TrainIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.train(db, p, maid_id, body.stat)


@router.post("/maids/{maid_id}/train/skip")                          # gems: class ends now
def maid_train_skip(maid_id: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return maid_life.train_skip(db, p, maid_id)


@router.get("/letter")                                               # the envelope (owner 11-29): a letter and its scene, at random
def get_letter(p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return letter.letter(db, p)


@router.get("/letters")                                              # owner 12-04: the envelope's inbox (newest first, unread = bold)
def get_letters(page: int = Query(0, ge=0), p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:   # page: 0 = newest
    return letter.inbox(db, p, page)


@router.post("/letters/{letter_id}/open")                            # owner 12-04: open one letter (stores the click ts)
def open_letter(letter_id: str, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return letter.open_letter(db, p, letter_id)


@router.post("/slot/spin")                                           # one spin (server draws and pays; logged)
def slot_spin(body: SpinIn, x_client: str = Header(""), p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    if p.status != "active":                                         # suspended / left players cannot play
        raise AppError(403, "player.inactive", "帳號已停用")
    return slot.player_spin(db, p, body.bet, body.spin_id, player.client_info(x_client))


@router.post("/events")                                              # behavior log from the page
def events(body: EventsIn, p: Player = Depends(current_player), db: Session = Depends(get_db)) -> dict:
    return {"stored": player.record(db, p, [e.model_dump() for e in body.events])}   # how many stored


class NewPlayerIn(BaseModel):                                        # POST /admin/players
    display_name: str = Field(..., min_length=1, max_length=50)      # shown in the admin list


@admin_router.get("/players/{player_id}/log")                        # one player's actions, newest first
def player_log(player_id: uuid.UUID, kind: str | None = Query(None, max_length=64), before: int | None = Query(None),
               limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    return player.log(db, player_id, kind, before, limit)


@admin_router.get("/players/{player_id}/ledger")                     # one player's points ledger, newest first
def player_ledger(player_id: uuid.UUID, kind: str | None = Query(None, max_length=64), before: int | None = Query(None),
                  limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    return pbl.ledger(db, player_id, kind, before, limit)


@admin_router.get("/players/{player_id}/maids")                      # owner 12-05: every maid this player has or had + her totals
def player_maids(player_id: uuid.UUID, db: Session = Depends(get_db)) -> list[dict]:
    return maid_log.maids(db, player_id)


@admin_router.get("/players/{player_id}/maids/{maid_id}/log")        # owner 12-05: 女僕履歷, newest first
def player_maid_log(player_id: uuid.UUID, maid_id: str = Path(..., max_length=12), kind: list[str] | None = Query(None),
                    before: int | None = Query(None), limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    return maid_log.history(db, player_id, maid_id, kind, before, limit)


@admin_router.get("/players/{player_id}/pbl")                        # points, badges, leaderboard places
def player_pbl(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.pbl_view(db, player_id)


class StatusIn(BaseModel):
    status: str = Field(..., pattern="^(active|suspended|left)$")
    reason: str = Field(..., min_length=1, max_length=500)


@admin_router.put("/players/{player_id}/status")                     # suspend / restore, with a reason (logged)
def player_status(player_id: uuid.UUID, body: StatusIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return player.set_status(db, player_id, body.status, body.reason, who)


class AdjustIn(BaseModel):
    kind: str = Field(..., min_length=1, max_length=64)
    delta: int = Field(..., ge=-1_000_000_000, le=1_000_000_000)
    reason: str = Field(..., min_length=1, max_length=500)


@admin_router.post("/players/{player_id}/points")                    # give / take points by hand, with a reason (logged)
def player_adjust(player_id: uuid.UUID, body: AdjustIn, who: str = Depends(admin), db: Session = Depends(get_db)) -> dict:
    return player.adjust_points(db, player_id, body.kind, body.delta, body.reason, who)


@admin_router.get("/players/{player_id}/slot")                       # one player's slot totals (spins, spins used, payouts)
def player_slot(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return slot.stats(db, player_id)


@admin_router.post("/players")                                       # a player without LINE / Facebook (admin use only)
def create_player(body: NewPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.create(db, body.display_name))     # the new player (existing view)


@admin_router.get("/players")                                        # list / search, before /players/{player_id}
def list_players(q: str | None = Query(None, max_length=100),
                 status: str | None = Query(None, pattern="^(active|suspended|left)$"),
                 limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                 db: Session = Depends(get_db)) -> dict:
    return player.search(db, q, status, limit, offset)               # {total, players}


class TesterIn(BaseModel):
    on: bool                                                         # true = 測試員 from now, false = normal player
    sim: bool = False                                                # owner 12-03: true = 模擬玩家 (plays with sim_settings)


@admin_router.put("/players/{player_id}/tester")                    # 測試員 tick (owner 12-02)
def put_tester(player_id: uuid.UUID, body: TesterIn, db: Session = Depends(get_db)) -> dict:
    return player.set_tester(db, player_id, body.on, body.sim)


@admin_router.post("/players/{player_id}/tester-login")              # owner 12-03: a short login code for the test browser
def post_tester_login(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return tester_login.issue(db, player_id)                         # {code, expires_at}; 404 off, 409 not a tester


class StartersIn(BaseModel):
    era: str = Field(..., max_length=60)                             # era code
    ids: list[str] = Field(default_factory=list, max_length=500)     # ticked era.json ids
    k: int = Field(..., ge=1, le=99)                                 # picture set (owner 12-02)


@admin_router.get("/starter-eras")                                  # 分配非時代女僕 (owner 12-02): the picker's era list
def starter_eras(db: Session = Depends(get_db)) -> list[dict]:
    return maid_assign.eras(db)


@admin_router.get("/players/{player_id}/starters")                  # the picker for one era
def get_starters(player_id: uuid.UUID, era: str = Query(..., max_length=60), k: int | None = Query(None, ge=1, le=99),
                 db: Session = Depends(get_db)) -> dict:
    return maid_assign.view(db, player_id, era, k)                   # k: the set picked in the pop-up


@admin_router.put("/players/{player_id}/starters")                  # 確定
def put_starters(player_id: uuid.UUID, body: StartersIn, db: Session = Depends(get_db)) -> dict:
    return maid_assign.save(db, player_id, body.era, body.ids, body.k)


@admin_router.get("/players/{player_id}")                            # one player
def get_player(player_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.get(db, player_id))                # 404 if missing


@admin_router.patch("/players/{player_id}")                          # suspend / reactivate
def set_status(player_id: uuid.UUID, body: AdminPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.update(db, player.get(db, player_id), {"status": body.status}))   # saved, shown
