"""Current player from `Authorization: Bearer <LINE ID token>` (yoii sends the raw LINE token on every call)."""
from fastapi import Depends, Header, HTTPException                   # FastAPI dependency, 401
from sqlalchemy.orm import Session                                   # type of the injected session only

from controller import line_auth, player, tester_login               # verify the token; upsert + login log; test browser codes
from core.database import get_db                                     # session per request
from model.player import Player                                      # return type


def current_player(authorization: str = Header(""), x_client: str = Header(""),
                   db: Session = Depends(get_db)) -> Player:         # every player route depends on this
    """X-Client (optional JSON: os, lang, in_client, line_ver) goes into the login event."""
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""   # strip "Bearer "
    if not token:                                                    # no token: not opened inside LINE
        raise HTTPException(401, detail={"code": "auth.no_token", "message": "請在 LINE 裡開啟"})
    if token.startswith(tester_login.PREFIX):                        # owner 12-03: the test browser's tester code, not LINE
        try:
            return tester_login.player_of(db, token)                 # the tester (dev / qa only)
        except line_auth.NotSignedIn as e:
            raise HTTPException(e.status, detail={"code": "auth.tester", "message": str(e)})
    try:
        sub, name, picture = line_auth.who(token)                    # LINE says who this is (+ profile picture, 0030)
    except line_auth.NotSignedIn as e:                               # bad or expired token
        raise HTTPException(e.status, detail={"code": "auth.line", "message": str(e)})
    p = player.sign_in(db, "line", sub, name, picture)               # LINE for now; X-Auth-Provider with sns_auth
    if line_auth.first_use(token):                                   # a new token = a login (once)
        player.on_login(db, p, sub, name, player.client_info(x_client))   # was member.on_login
    return p                                                         # the signed-in player
