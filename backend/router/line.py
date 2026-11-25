"""POST /api/v1/line/webhook: events from the maid's LINE official account."""
import json

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from controller import line_webhook

router = APIRouter(prefix="/line", tags=["line"])


@router.post("/webhook")
async def webhook(request: Request, tasks: BackgroundTasks, x_line_signature: str = Header("")) -> dict:
    body = await request.body()                                      # raw bytes: needed for the signature
    if not line_webhook.verify(body, x_line_signature):
        raise HTTPException(401, detail={"code": "line.bad_signature", "message": "簽章錯誤"})
    tasks.add_task(line_webhook.handle, json.loads(body).get("events", []))   # answer after the 200
    return {"ok": True}                                              # LINE wants 200 fast (also for Verify)
