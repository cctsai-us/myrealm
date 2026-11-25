"""What the page needs before anyone signs in."""
import os                                                            # LINE_LIFF_ID from envs/.env.<env>

from fastapi import APIRouter

router = APIRouter(prefix="/liff", tags=["liff"])


@router.get("/config")                                               # the page asks which LIFF app to init
def config() -> dict:
    return {"liff_id": os.environ["LINE_LIFF_ID"]}                   # per environment, from envs/.env.<env>
