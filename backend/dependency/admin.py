"""Admin calls: a Cloudflare Access login (the admin site, Cf-Access-Jwt-Assertion) or X-Admin-Key = ADMIN_KEY (scripts)."""
import hmac                                                           # constant-time key compare
import os                                                             # settings from the env file

import jwt                                                            # PyJWT: verify the Access token
from fastapi import Header, HTTPException                             # header input, 401

_jwks: dict[str, jwt.PyJWKClient] = {}                                # Access public keys per team, cached by PyJWKClient


def _access_email(token: str) -> str | None:
    """The signed-in operator's email if the Access token is valid for this application, else None."""
    team, aud = os.getenv("CF_ACCESS_TEAM_DOMAIN", ""), os.getenv("CF_ACCESS_AUD", "")   # e.g. yoii-01.cloudflareaccess.com
    if not (token and team and aud):                                  # not configured or no token: not an Access login
        return None
    client = _jwks.setdefault(team, jwt.PyJWKClient(f"https://{team}/cdn-cgi/access/certs"))   # fetched once, keys cached
    try:
        key = client.get_signing_key_from_jwt(token).key              # the key that signed this token
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=aud, issuer=f"https://{team}")  # sig, aud, iss, exp
        if claims.get("email"):                                       # a person signed in through Access
            return claims["email"]                                    # who signed in (for audit logs)
        e2e = os.getenv("CF_ACCESS_E2E_ID", "")                       # the one service token allowed in (env, not code)
        if e2e and hmac.compare_digest(claims.get("common_name", ""), e2e):   # Access signed it for that token
            return "service:e2e"                                      # audit name; the id itself is never logged
        return None                                                   # any other service token: refused
    except (jwt.PyJWTError, jwt.PyJWKClientError):                    # bad, expired or foreign token; keys unreachable
        return None


def admin(x_admin_key: str = Header(""), cf_access_jwt_assertion: str = Header("")) -> str:
    """Returns who is calling: the Access email, or "admin-key" for scripts; 401 otherwise."""
    email = _access_email(cf_access_jwt_assertion)                    # the admin site path
    if email:
        return email
    key = os.getenv("ADMIN_KEY", "")                                  # the script path
    if key and hmac.compare_digest(key, x_admin_key):
        return "admin-key"
    raise HTTPException(401, detail={"code": "admin.unauthorized", "message": "請先登入後台"})
