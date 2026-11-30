"""Who is calling: verify the LINE ID token with LINE (yoii custom/tech0050/controller/liff.py `who`)."""
import os                                                            # LINE_CHANNEL_ID from envs/.env.<env>
import threading                                                     # login-once lock
import time                                                          # cache expiry

import httpx                                                         # HTTP client, as yoii

VERIFY = "https://api.line.me/oauth2/v2.1/verify"                   # LINE's ID token check (free)
_seen: dict[str, tuple[str, str | None, float]] = {}                 # token -> (sub, name, valid until): <= 10 min
_logged: dict[str, float] = {}                                       # token -> login logged until (10 min)
_lock = threading.Lock()


class NotSignedIn(Exception):
    status = 401                                                     # router turns it into HTTP 401


def first_use(id_token: str) -> bool:
    """True exactly once per verified token within its cache time (thread-safe): that request logs the login, so
    five requests at once with a new token give one login event."""
    now = time.time()
    with _lock:
        if _logged.get(id_token, 0) > now:
            return False
        if len(_logged) > 10_000:                                    # keep memory bounded
            for k in [k for k, v in _logged.items() if v <= now]:
                del _logged[k]
        _logged[id_token] = now + 600
        return True


def who(id_token: str) -> tuple[str, str | None, str | None]:
    """(LINE user id, display name, picture URL) for a valid token, else NotSignedIn."""
    now = time.time()
    hit = _seen.get(id_token)                                        # same token again within 10 min: no LINE call
    if hit and hit[2] > now:
        return hit[0], hit[1], hit[3]
    try:
        r = httpx.post(VERIFY, data={"id_token": id_token, "client_id": os.environ["LINE_CHANNEL_ID"]}, timeout=10)
    except httpx.HTTPError as e:                                     # LINE unreachable: ask to retry
        raise NotSignedIn(f"LINE unreachable: {type(e).__name__}") from e
    if r.status_code != 200:                                         # expired / forged / other channel's token
        try:
            why = r.json().get("error_description", r.status_code)   # LINE's reason, e.g. "IdToken expired."
        except ValueError:                                           # not JSON (proxy error page)
            why = r.status_code
        raise NotSignedIn(f"LINE: {why}")
    d = r.json()                                                     # {"sub", "name", "exp", ...}
    if len(_seen) > 10_000:                                          # keep memory bounded
        for k in [k for k, v in _seen.items() if v[2] <= now]:
            del _seen[k]
    _seen[id_token] = (d["sub"], d.get("name"), min(float(d.get("exp", 0)), now + 600), d.get("picture"))
    return d["sub"], d.get("name"), d.get("picture")
