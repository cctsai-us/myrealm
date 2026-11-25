"""Current player from `Authorization: Bearer <LINE ID token>` (yoii sends the raw LINE token on every call)."""
from fastapi import Depends, Header, HTTPException                   # FastAPI dependency
from sqlalchemy.orm import Session

from controller import line_auth, member, player                     # verify + upsert + login log
from core.database import get_db                                     # session per request
from model.player import Player


def current_player(authorization: str = Header(""), x_client: str = Header(""),
                   db: Session = Depends(get_db)) -> Player:
    """X-Client (optional JSON: os, lang, in_client, line_ver) goes into the login event."""
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""   # strip "Bearer "
    if not token:
        raise HTTPException(401, detail={"code": "auth.no_token", "message": "請在 LINE 裡開啟"})
    try:
        sub, name = line_auth.who(token)                             # LINE says who this is
    except line_auth.NotSignedIn as e:
        raise HTTPException(e.status, detail={"code": "auth.line", "message": str(e)})
    p = player.sign_in(db, sub, name)                                # create or refresh the player
    if line_auth.first_use(token):                                   # a new token = a login (once)
        member.on_login(db, p, sub, name, member.client_info(x_client))
    return p
