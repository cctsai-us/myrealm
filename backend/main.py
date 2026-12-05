"""My Maid API. From backend/: python ../script/env_run.py ../envs/.env.dev python -m uvicorn main:api --port 4800"""
import os                                                            # settings come from env (env_run.py), as yoii

from fastapi import FastAPI, Request                                 # same framework as yoii
from fastapi.responses import JSONResponse                           # AppError -> detail={"code","message"}
from fastapi.middleware.cors import CORSMiddleware                   # only needed if web and API differ in host

api = FastAPI(title="myrealm API", version="0.1.0")                  # the one app
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]   # empty: same origin only
api.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])         # cross-origin calls, if any
from helper.errors import AppError                                   # noqa: E402 - {"code","message"} errors
from router import asset, books, e2e_report, era, fees, figure, image_report, label, maid, mansion, npc_rules, pbl, player_level, player, screen, shop, slot   # noqa: E402 - game modules (player + admin)
from router.liff import router as liff_router                       # noqa: E402 - routers after app setup, as yoii
from router.line import router as line_router                       # noqa: E402 - LINE webhook
from router.admin import router as admin_router                     # noqa: E402 - settings, words
api.include_router(liff_router, prefix="/api/v1")                    # /api/v1/liff/config
api.include_router(line_router, prefix="/api/v1")                    # /api/v1/line/webhook
api.include_router(admin_router, prefix="/api/v1")                   # /api/v1/admin/settings/{key}, words
for mod in (maid, mansion, player, pbl, asset, era, figure, screen, slot, label, e2e_report, image_report, shop, fees, npc_rules, books, player_level):               # /api/v1/maid, /mansion, ..., /admin/eras, /admin/sites
    api.include_router(mod.router, prefix="/api/v1")                 # the module's player routes
    api.include_router(mod.admin_router, prefix="/api/v1")           # /api/v1/admin/...


@api.exception_handler(AppError)                                     # every AppError raised anywhere
def app_error(request: Request, e: AppError) -> JSONResponse:         # same shape as HTTPException(detail=...)
    return JSONResponse({"detail": e.detail}, status_code=e.status)  # {"detail": {"code","message"}}


@api.get("/health")                                                  # deploy probe through the real domain
def health() -> dict:                                                # no DB, no auth
    return {"status": "healthy"}                                     # always the same
