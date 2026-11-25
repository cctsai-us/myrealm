"""My Maid API. From backend/: python ../script/env_run.py ../envs/.env.dev python -m uvicorn main:api --port 4800"""
import os                                                            # settings come from env (env_run.py), as yoii

from fastapi import FastAPI, Request                                 # same framework as yoii
from fastapi.responses import JSONResponse                           # AppError -> detail={"code","message"}
from fastapi.middleware.cors import CORSMiddleware                   # only needed if web and API differ in host

api = FastAPI(title="myrealm API", version="0.1.0")                  # the one app
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]   # empty: same origin only
api.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
from helper.errors import AppError                                   # noqa: E402
from router import asset, maid, mansion, member, pbl                # noqa: E402 - game modules (player + admin)
from router.liff import router as liff_router                       # noqa: E402 - routers after app setup, as yoii
from router.player import router as player_router                   # noqa: E402
from router.line import router as line_router                       # noqa: E402
from router.admin import router as admin_router                     # noqa: E402
api.include_router(liff_router, prefix="/api/v1")                    # /api/v1/liff/config
api.include_router(player_router, prefix="/api/v1")                  # /api/v1/me
api.include_router(line_router, prefix="/api/v1")                    # /api/v1/line/webhook
api.include_router(admin_router, prefix="/api/v1")                   # /api/v1/admin/settings/{key}, words
for mod in (maid, mansion, member, pbl, asset):                      # /api/v1/maid, /mansion, /member, /me/points ...
    api.include_router(mod.router, prefix="/api/v1")
    api.include_router(mod.admin_router, prefix="/api/v1")           # /api/v1/admin/...


@api.exception_handler(AppError)
def app_error(request: Request, e: AppError) -> JSONResponse:         # same shape as HTTPException(detail=...)
    return JSONResponse({"detail": e.detail}, status_code=e.status)


@api.get("/health")                                                  # deploy probe through the real domain
def health() -> dict:
    return {"status": "healthy"}
