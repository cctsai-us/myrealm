"""Admin API (X-Admin-Key = ADMIN_KEY): settings (prompts, fixed replies, limits) and the maid-name word list.
Data is seeded here, not in code. Module-specific admin routes live in router/{maid,mansion,member,pbl,asset}.py."""
import uuid                                                          # player ids (the battle list filter)
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from controller import battle, commerce, district, econ_sim, estate_area, metro, metro_view, stars, weather, raid, schema, gpu_status, image_check, maid, outfit_render, render_log, maid_life, maid_state, npc, screen, setting, theme, workflow   # + render workflows, game screens, themes (11-29); 我的莊園 › 都市管理 metro (12-02); GPU status, maid life, NPC players (12-01)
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
                   kind: str | None = Query(None, pattern="^(figure|fig_maid|starter|rift|maid)$"),   # owner 12-03: one character kind
                   db: Session = Depends(get_db)) -> dict:
    return render_log.recent(db, limit, era, group, status, kind)    # HTTP only


class CheckIn(BaseModel):                                            # one verdict (script/image_check.py)
    asset_id: uuid.UUID                                              # the picture
    result: str = Field(pattern="^(ok|flag)$")                       # ok / flag
    reason: str | None = Field(None, max_length=500)                 # the broken rule (flag)


@router.get("/image-checks/todo")                                    # owner 12-03: pictures not looked at yet
def image_checks_todo(limit: int = Query(20, ge=1, le=200), db: Session = Depends(get_db)) -> list[dict]:
    return image_check.todo(db, limit)                               # HTTP only


@router.post("/image-checks")                                        # owner 12-03: record one verdict
def image_checks_add(body: CheckIn, db: Session = Depends(get_db)) -> dict:
    return image_check.record(db, body.asset_id, body.result, body.reason)


@router.get("/image-checks")                                         # owner 12-03: the 建議移除 table
def image_checks_list(state: str = Query("open", pattern="^(open|kept|redrawn|deleted|ok)$"), db: Session = Depends(get_db)) -> list[dict]:
    return image_check.flags(db, state)


@router.get("/image-checks/counts")                                  # owner 12-03: the line above the table (before /{check_id})
def image_checks_counts(db: Session = Depends(get_db)) -> dict:
    return image_check.counts(db)                                    # HTTP only


@router.post("/image-checks/{check_id}/keep")                        # owner 12-03: 保留
def image_checks_keep(check_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return image_check.keep(db, check_id)


@router.post("/image-checks/{check_id}/reopen")                      # owner 12-03: 已保留 -> 待處理 again
def image_checks_reopen(check_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return image_check.reopen(db, check_id)                          # HTTP only


@router.get("/image-checks/{check_id}/preview")                      # owner 12-03 (A): the confirm box numbers
def image_checks_preview(check_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return image_check.preview(db, check_id)                         # HTTP only


@router.post("/image-checks/{check_id}/redraw")                      # owner 12-03: 重畫
def image_checks_redraw(check_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return image_check.redraw(db, check_id)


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


@router.get("/stamina-regen/preview")                                 # owner 12-05: 角色屬性 page, minutes to full by level (nothing stored)
def stamina_regen_preview(formula: str = Query(..., max_length=500), db: Session = Depends(get_db)) -> dict:
    return maid_state.regen_table(db, formula)


@router.get("/pay/preview")                                          # owner 12-05: 角色屬性 page, wage / bonus / debt by level (nothing stored)
def pay_preview(wage: str = Query(..., max_length=500), bonus: str = Query(..., max_length=500), days: int | None = Query(None, ge=0, le=365),
                db: Session = Depends(get_db)) -> dict:
    return maid_life.pay_table(db, wage, bonus, days)


@router.get("/training/preview")                                     # owner 12-05: 角色屬性 page, training results by level (nothing stored)
def training_preview(rules: str = Query(..., max_length=2000), db: Session = Depends(get_db)) -> dict:
    return maid_life.training_preview(db, rules)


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
    days: int = Field(30, ge=1, le=365)
    runs: int = Field(20, ge=1, le=100)                              # a crowd per run: fewer runs than before
    players: int = Field(100, ge=2, le=500)                          # owner 12-03: the crowd (raids rob each other)
    events_per_day: int | None = Field(None, ge=0, le=100)           # tried on the page; None = setting events_per_day
    era: str = Field("honnoji_1582", max_length=64)                  # whose events, starters, rifts
    npcs: int = Field(0, ge=0, le=500)                               # owner 12-03: NPC players (npc_rules); 0 = none


@router.post("/econ-sim/run")                                        # 經濟模擬 (owner 12-01): compute only, writes nothing
def econ_run(body: EconIn, db: Session = Depends(get_db)) -> dict:
    return econ_sim.run(db, body.wages, body.unpaid_days, body.days, body.runs, body.era, body.players, body.events_per_day, body.npcs)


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


class PhotoIn(BaseModel):
    url: str | None = Field(None, max_length=2000)                   # pasted photo URL; empty = Wikidata's


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/photo")      # 換照片 (owner 12-04)
def landmark_photo(metro_id: str, landmark_id: str, body: PhotoIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_photo(db, metro_id, landmark_id, body.url)


class AreaIn(BaseModel):
    r1_km: float = Field(..., ge=0)                                  # inner radius
    r2_km: float = Field(..., gt=0)                                  # outer radius
    max_alt_m: int = Field(..., gt=0)                                # highest altitude


@router.put("/metros/{metro_id}/estate_area")                        # 莊園範圍 of one metro; body null = default (owner 12-03)
def metro_area(metro_id: str, body: AreaIn | None = None, db: Session = Depends(get_db)) -> dict:
    return metro.set_area(db, metro_id, body.model_dump() if body else None)


@router.get("/metros/{metro_id}/estate_area/try")                    # 試抽: n points, nothing saved
def metro_area_try(metro_id: str, n: int = Query(5, ge=1, le=20), db: Session = Depends(get_db)) -> dict:
    return {"rule": estate_area.rule(db, metro_id), "points": [estate_area.pick(db, metro_id) for _ in range(n)]}


@router.get("/metros/{metro_id}/view")                               # Metros page: one metro's 3D params (owner 12-04)
def metro_view_get(metro_id: str, db: Session = Depends(get_db)) -> dict:
    return {"view": metro_view.get(db, metro_id)}                    # null = not saved yet


@router.put("/metros/{metro_id}/view")                               # save them; 400 with the field's path when wrong
def metro_view_put(metro_id: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return {"view": metro_view.put(db, metro_id, body)}              # what the file holds after the write


@router.get("/commerce")                                             # 商業區 (owner 12-05): a metro's areas + streets
def commerce_list(metro: str = Query(...), db: Session = Depends(get_db)) -> dict:
    return {"commerce": commerce.of_metro(db, metro)}


@router.post("/commerce")                                            # a new area; 400 with the field's path when wrong
def commerce_new(body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return {"commerce": commerce.put(db, None, body)}


@router.put("/commerce/{cid}")                                       # replace one area
def commerce_put(cid: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return {"commerce": commerce.put(db, cid, body)}


@router.get("/commerce/{cid}")                                       # one area + streets
def commerce_get(cid: str, db: Session = Depends(get_db)) -> dict:
    return {"commerce": commerce.get(db, cid)}


@router.get("/commerce/{cid}/buildings")                             # its buildings
def commerce_buildings(cid: str, db: Session = Depends(get_db)) -> dict:
    return {"buildings": commerce.for_player(db, cid)}           # + x, z like the app (the preview draws them)


@router.post("/commerce/{cid}/buildings/import")                     # the whole list at once (replaces it)
def commerce_import(cid: str, body: list = Body(...), db: Session = Depends(get_db)) -> dict:
    return commerce.import_all(db, cid, body)                        # {"count": n}


@router.post("/commerce/{cid}/buildings")                            # 蓋一棟
def building_new(cid: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return {"building": commerce.build(db, cid, body)}


@router.get("/commerce/{cid}/plots")                                 # its squares (owner 12-05)
def commerce_plots(cid: str, db: Session = Depends(get_db)) -> dict:
    return {"plots": commerce.plots(db, cid)}


@router.post("/commerce/{cid}/plots/build")                          # 建格子: {setback_m}; replaces the squares
def commerce_plots_build(cid: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return commerce.build_plots(db, cid, body.get("setback_m"))      # {"count": n}


@router.post("/commerce/{cid}/place")                                # 放一棟 on squares: {square_id, n, d_m, …}
def commerce_place(cid: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return commerce.place(db, cid, body)                             # {"building", "check"}


@router.patch("/buildings/{bid}")                                    # 改一棟
def building_patch(bid: str, body: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    return {"building": commerce.change(db, bid, body)}


@router.delete("/buildings/{bid}")                                   # 拆一棟
def building_delete(bid: str, db: Session = Depends(get_db)) -> dict:
    return commerce.tear_down(db, bid)


@router.put("/stars")                                                # 星表匯入 (owner 12-04 "B"): the whole list; 400 with the field
def stars_put(body: list = Body(...)) -> dict:
    return stars.put(body)                                           # {"count": n}


@router.get("/metros/{metro_id}/preview")                            # Metros 預覽: what the player gets for this metro (owner 12-04)
def metro_preview(metro_id: str, db: Session = Depends(get_db)) -> dict:
    return district.preview(db, metro_id)                            # 404 district.none when it has no district


@router.post("/metros/{metro_id}/weather/refresh")                   # drop the cached weather, fetch it again (owner 12-04)
def metro_weather_refresh(metro_id: str, db: Session = Depends(get_db)) -> dict:
    return {"weather": weather.refresh(db, metro_id)}                # null = no params or Open-Meteo down


class TopIn(BaseModel):
    top: bool                                                        # true = pin to the top, false = unpin


@router.put("/metros/{metro_id}/top")                                # 📌 on a metro row (owner 12-03)
def metro_top(metro_id: str, body: TopIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_top(db, metro_id, body.top)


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


@router.post("/metros/{metro_id}/gen25d")                            # 產生 2.5D button (world map tab, owner 12-03)
def metro_gen25d(metro_id: str, db: Session = Depends(get_db)) -> dict:
    return outfit_render.landmark_25d(db, metro_id)


@router.get("/metros/{metro_id}/gen25d/status")                      # per landmark: state + pictures, polled by the page
def metro_gen25d_status(metro_id: str, db: Session = Depends(get_db)) -> dict:
    return outfit_render.landmark_status(db, metro_id)


@router.post("/metros/{metro_id}/landmarks/{landmark_id}/gen25d/front")   # 插隊: this landmark's job goes next (owner 12-03)
def landmark_front(metro_id: str, landmark_id: str) -> dict:
    return outfit_render.landmark_front(metro_id, landmark_id)


class ImageIn(BaseModel):
    asset_id: str | None = None                                      # the picked picture; null clears it


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/image")      # click a result = the landmark's image
def landmark_image(metro_id: str, landmark_id: str, body: ImageIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_image(db, metro_id, landmark_id, body.asset_id)


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/latest")     # the render worker, after registering a result (owner 12-04)
def landmark_latest(metro_id: str, landmark_id: str, body: ImageIn, db: Session = Depends(get_db)) -> dict:
    return metro.keep_latest(db, metro_id, landmark_id, body.asset_id or "")


@router.delete("/metros/{metro_id}/landmarks/{landmark_id}/pictures/{asset_id}")   # [x] on a result (owner 12-04)
def landmark_picture_delete(metro_id: str, landmark_id: str, asset_id: str, db: Session = Depends(get_db)) -> dict:
    return metro.delete_picture(db, metro_id, landmark_id, asset_id)


class GenHintIn(BaseModel):
    keep: str | None = Field(None, max_length=200)                   # what must stay
    lawn: str | None = Field(None, max_length=200)                   # lawn shape


@router.put("/metros/{metro_id}/landmarks/{landmark_id}/gen_hint")   # 2.5D 設定 (owner 12-04)
def landmark_gen_hint(metro_id: str, landmark_id: str, body: GenHintIn, db: Session = Depends(get_db)) -> dict:
    return metro.set_gen_hint(db, metro_id, landmark_id, body.keep, body.lawn)


@router.get("/schemas")                                              # 系統 › 資料範本 (owner 12-03): every template file
def schemas() -> dict:
    return schema.list_all()


@router.get("/schemas/{path:path}")                                  # one template + the data files named like it
def schema_one(path: str) -> dict:
    return schema.get(path)
