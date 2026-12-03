"""Admin API (X-Admin-Key = ADMIN_KEY): settings (prompts, fixed replies, limits) and the maid-name word list.
Data is seeded here, not in code. Module-specific admin routes live in router/{maid,mansion,member,pbl,asset}.py."""
import uuid                                                          # player ids (the battle list filter)
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import battle, econ_sim, metro, raid, gpu_status, maid, outfit_render, render_log, maid_life, npc, screen, setting, theme, workflow   # + render workflows, game screens, themes (11-29); 我的莊園 › 都市管理 metro (12-02); GPU status, maid life, NPC players (12-01)
from core.database import get_db
from dependency.admin import admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])


@router.get("/gpu-status")                                          # owner 12-01: cards, running jobs, queue (gpu_mgmt) + our queues
def gpu_status_view() -> dict:
    return gpu_status.overview()                                     # HTTP only


@router.get("/renders/recent")                                      # owner 12-01: every generated picture + where it belongs, jobs not finished
def renders_recent(limit: int = Query(200, ge=1, le=500), era: str | None = Query(None, max_length=60),
                   group: str | None = Query(None, pattern="^(character|scene|other)$"),
                   status: str | None = Query(None, pattern="^(pending|approved|rejected)$"),
                   db: Session = Depends(get_db)) -> dict:
    return render_log.recent(db, limit, era, group, status)          # HTTP only


@router.post("/renders/failed/clear")                               # owner 12-01: clear the failed records the page shows
def renders_failed_clear(job_ids: list[str] = Body(..., embed=True, alias="jobs", max_length=500)) -> dict:
    return outfit_render.clear_failed(job_ids)                       # HTTP only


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


class StatTestIn(BaseModel):                                         # POST /admin/battle/stat-test (owner 12-02)
    a: dict[str, dict[str, Any]]                                     # {stat: {value, max}}
    b: dict[str, dict[str, Any]]                                     # the other side (no max: a rift)
    prefer: str | None = Field(None, max_length=20)                  # the event's preferred stat
    seed: int = Field(1, ge=1)                                       # which fight
    formulas: dict[str, str] | None = None                           # try these instead of the saved ones (not saved)


@router.post("/battle/stat-test")                                    # the 對戰 page's stat formula tester
def battle_stat_test(body: StatTestIn, db: Session = Depends(get_db)) -> dict:
    return battle.admin_stat_test(db, body.a, body.b, body.prefer, body.seed, body.formulas)


class RaidTestIn(BaseModel):                                         # POST /admin/raid/test (owner 12-02)
    stats: dict[str, dict[str, Any]]                                 # the raider maid {stat: {value, max}}
    coins: int = Field(..., ge=0)                                    # the victim's wallet
    rules: dict[str, Any] | None = None                              # try these raid_rules keys instead of the saved ones (not saved)


@router.post("/raid/test")                                           # the 對戰 page's 搜寶 tester
def raid_test(body: RaidTestIn, db: Session = Depends(get_db)) -> dict:
    return raid.admin_test(db, body.stats, body.coins, body.rules)


@router.get("/battles")                                              # the admin 對戰 page's list
def battles(limit: int = Query(50, ge=1, le=500), player_id: uuid.UUID | None = Query(None), db: Session = Depends(get_db)) -> list[dict]:
    return battle.admin_list(db, limit, player_id)


class NpcIn(BaseModel):                                              # POST /admin/npc
    n: int = Field(..., ge=1, le=200)                                # how many NPC players to make


@router.post("/npc")                                                 # make NPC players (owner 12-01)
def npc_create(body: NpcIn, db: Session = Depends(get_db)) -> dict:
    return npc.create(db, body.n)


@router.get("/npc")                                                  # the NPC page's list
def npc_list(db: Session = Depends(get_db)) -> list[dict]:
    return npc.admin_list(db)


@router.post("/npc/tick")                                            # worker/npc.py: one round of NPC actions
def npc_tick(db: Session = Depends(get_db)) -> dict:
    return npc.tick(db)


@router.post("/maids/daily")                                         # worker/daily.py: wages, unpaid days, leaving, expired offers
def maids_daily(db: Session = Depends(get_db)) -> dict:
    return maid_life.daily_all(db)


class EconIn(BaseModel):                                             # POST /admin/econ-sim/run
    wages: dict[str, int] = Field(default_factory=dict)              # level -> coins a day (typed on the page, not saved)
    unpaid_days: int = Field(0, ge=0, le=60)                         # 0 = nobody leaves
    win_rates: list[float] = Field(..., min_length=1, max_length=5)  # e.g. [0.3, 0.5, 0.7]
    days: int = Field(30, ge=1, le=365)
    runs: int = Field(200, ge=1, le=1000)
    era: str = Field("honnoji_1582", max_length=64)                  # whose mission fees
    slot_mode: str | None = Field(None, pattern="^(paytable|random)$")   # None = as the slot is set now


@router.post("/econ-sim/run")                                        # 經濟模擬 (owner 12-01): compute only, writes nothing
def econ_run(body: EconIn, db: Session = Depends(get_db)) -> dict:
    return econ_sim.run(db, body.wages, body.unpaid_days, body.win_rates, body.days, body.runs, body.era, body.slot_mode)


class EconSaveIn(BaseModel):                                         # POST /admin/econ-sim/runs
    name: str = Field(..., min_length=1, max_length=100)             # what the owner calls it
    params: EconIn                                                   # what was typed (same checks as a run)
    results: dict                                                    # what the run gave back


@router.post("/econ-sim/runs")                                       # 儲存 (owner 12-01)
def econ_save(body: EconSaveIn, db: Session = Depends(get_db)) -> dict:
    return econ_sim.save(db, body.name, body.params.model_dump(), body.results)


@router.get("/econ-sim/runs")                                        # 已儲存 list
def econ_saved(db: Session = Depends(get_db)) -> list[dict]:
    return econ_sim.saved(db)


@router.get("/econ-sim/runs/{run_id}")                               # open one
def econ_one(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return econ_sim.one(db, run_id)


@router.delete("/econ-sim/runs/{run_id}")                            # 刪除 (owner 12-01)
def econ_delete(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return econ_sim.remove(db, run_id)


class PickIn(BaseModel):
    picked: bool                                                     # 選用 on / off


class RemoveIn(BaseModel):
    removed: bool = True                                             # ✕ = true; false puts the label back


@router.get("/metros")                                              # 都市管理: every metro + landmarks (removed ones included)
def metros(db: Session = Depends(get_db)) -> dict:
    return metro.data(db)


@router.get("/metros/status")                                       # 都市管理: queued / running, polled by the page
def metros_status() -> dict:
    return metro.status()


@router.post("/metros/propose")                                     # 提案 button: queue one Wikidata -> Gemma run
def metros_propose(db: Session = Depends(get_db)) -> dict:
    return metro.propose(db)


@router.post("/metros/merge")                                       # worker/metro.py: one metro's result
def metros_merge(found: list[dict[str, Any]] = Body(...), db: Session = Depends(get_db)) -> dict:
    return metro.merge(db, found)


@router.put("/metros/{metro_id}/picked")                            # 選用 tick
def metro_pick(metro_id: str, body: PickIn, db: Session = Depends(get_db)) -> dict:
    return metro.pick_metro(db, metro_id, body.picked)


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/removed")   # ✕ on a landmark label
def landmark_remove(metro_id: str, landmark_id: str, body: RemoveIn, db: Session = Depends(get_db)) -> dict:
    return metro.remove_landmark(db, metro_id, landmark_id, body.removed)


class GenIn(BaseModel):
    gen: bool                                                        # true = in the 2.5D column


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/gen")       # drag into / ✕ out of the 2.5D column
def landmark_gen(metro_id: str, landmark_id: str, body: GenIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_gen(db, metro_id, landmark_id, body.gen)


class PinIn(BaseModel):
    pin: bool                                                        # true = make the pin, false = remove it


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/pin")       # 圖釘 column
def landmark_pin(metro_id: str, landmark_id: str, body: PinIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_pin(db, metro_id, landmark_id, body.pin)
