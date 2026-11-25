# 提案 P0：最小可測的 LINE MINI App（2026-11-22，等老闆說「可以」才動手）

目標：在手機 LINE 裡打開 → LIFF 登入 → 後端向 LINE 驗證 → 建立玩家 → 畫面顯示「歡迎，<LINE 名字>」。
全部照 yoii 的寫法（`~/dev/yoii` 與 0050 的 `web/apps/site/src/lib/liff.ts`）。

## 1. 目錄
```
backend/                         python 3.12，conda env myrealm（照 yoii 版本：fastapi 0.109、sqlalchemy 2.0.25、alembic 1.20）
  main.py                        建 app、掛 router、/health
  core/database.py               engine、SessionLocal、get_db（照 yoii）
  model/core/base.py             Base、IdMixin（uuid7）、AuditMixin（毫秒時間戳）（照 yoii，去掉 tenant）
  model/player.py                game.player
  controller/line_auth.py        向 LINE 驗證 ID token（照 yoii liff.who，含 10 分鐘快取）
  controller/player.py           建立或更新玩家
  dependency/line.py             從 Authorization: Bearer <LINE ID token> 取得目前玩家
  router/liff.py                 GET /api/v1/liff/config
  router/player.py               GET /api/v1/me
  migrations/                    alembic（照 yoii：0001_ 手動編號）
  tests/test_me.py               假的 LINE 驗證，不打外部
web/                             npm workspace + turbo（照 yoii）
  apps/maid/                     Next.js 16 + next-intl，先只有 zh-TW 文字（en 檔留空架子）
    src/lib/liff.ts              載入 LIFF SDK、登入、取 ID token（照 0050）
    src/lib/api.ts               呼叫後端，錯誤格式 {code, message}（照 yoii）
    src/app/[locale]/page.tsx    首頁：歡迎 <名字>
script/env_run.py                從 yoii 複製：讀 envs/.env.dev 再執行指令
docker/caddy/myrealm.caddy       要加進 yoii 的 Caddyfile 的一段（見第 4 節）
```
連接埠：API 4800、網頁 4900（目前沒人用）。

## 2. 後端主要程式

### `backend/main.py`
```python
"""My Maid API. From backend/: python ../script/env_run.py ../envs/.env.dev python -m uvicorn main:api --port 4800"""
import os                                                            # settings come from env (env_run.py), as yoii

from fastapi import FastAPI                                          # same framework as yoii
from fastapi.middleware.cors import CORSMiddleware                   # only needed if web and API differ in host

api = FastAPI(title="myrealm API", version="0.1.0")                  # the one app
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]   # empty: same origin only
api.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
from router.liff import router as liff_router                       # noqa: E402 - routers after app setup, as yoii
from router.player import router as player_router                   # noqa: E402
api.include_router(liff_router, prefix="/api/v1")                    # /api/v1/liff/config
api.include_router(player_router, prefix="/api/v1")                  # /api/v1/me


@api.get("/health")                                                  # deploy probe through the real domain
def health() -> dict:
    return {"status": "healthy"}
```

### `backend/model/player.py`
```python
"""A player = one LINE user. Only the LINE user id and display name; never ID numbers, address, phone (CLAUDE.md)."""
from typing import Optional                                          # nullable columns

from sqlalchemy import BigInteger, Text                              # column types
from sqlalchemy.orm import Mapped, mapped_column                     # typed columns

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at (ms)

SCHEMA = "game"                                                      # every table in a schema, as yoii


class Player(IdMixin, AuditMixin, Base):
    __tablename__ = "player"
    __table_args__ = {"schema": SCHEMA}
    line_user_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False)   # LINE "sub", stable per channel
    display_name: Mapped[Optional[str]] = mapped_column(Text)                     # LINE name, refreshed at sign-in
    last_seen_at: Mapped[Optional[int]] = mapped_column(BigInteger)               # unix ms of the last request
```

### `backend/controller/line_auth.py`
```python
"""Who is calling: verify the LINE ID token with LINE (yoii custom/tech0050/controller/liff.py `who`)."""
import os                                                            # LINE_CHANNEL_ID from envs/.env.<env>
import time                                                          # cache expiry

import httpx                                                         # HTTP client, as yoii

VERIFY = "https://api.line.me/oauth2/v2.1/verify"                   # LINE's ID token check (free)
_seen: dict[str, tuple[str, str | None, float]] = {}                 # token -> (sub, name, valid until): ≤ 10 min


class NotSignedIn(Exception):
    status = 401                                                     # router turns it into HTTP 401


def who(id_token: str) -> tuple[str, str | None]:
    """(LINE user id, display name) for a valid token, else NotSignedIn."""
    now = time.time()
    hit = _seen.get(id_token)                                        # same token again within 10 min: no LINE call
    if hit and hit[2] > now:
        return hit[0], hit[1]
    try:
        r = httpx.post(VERIFY, data={"id_token": id_token, "client_id": os.environ["LINE_CHANNEL_ID"]}, timeout=10)
    except httpx.HTTPError as e:                                     # LINE unreachable: ask to retry
        raise NotSignedIn(f"LINE unreachable: {type(e).__name__}") from e
    if r.status_code != 200:                                         # expired / forged / other channel's token
        raise NotSignedIn(f"LINE: {r.json().get('error_description', r.status_code)}")
    d = r.json()                                                     # {"sub", "name", "exp", ...}
    if len(_seen) > 10_000:                                          # keep memory bounded
        for k in [k for k, v in _seen.items() if v[2] <= now]:
            del _seen[k]
    _seen[id_token] = (d["sub"], d.get("name"), min(float(d.get("exp", 0)), now + 600))
    return d["sub"], d.get("name")
```

### `backend/controller/player.py`
```python
"""Players: created on first sign-in, name and last_seen refreshed afterwards."""
from sqlalchemy import select                                        # queries
from sqlalchemy.orm import Session                                   # DB session

from helper.time import now_ms                                       # unix ms, as yoii
from model.player import Player


def sign_in(db: Session, line_user_id: str, name: str | None) -> Player:
    p = db.scalars(select(Player).where(Player.line_user_id == line_user_id)).first()   # known player?
    if p is None:                                                    # first visit: create
        p = Player(line_user_id=line_user_id)
        db.add(p)
    if name:                                                         # keep the LINE name current
        p.display_name = name
    p.last_seen_at = now_ms()
    db.commit()                                                      # controller commits, as yoii
    return p


def view(p: Player) -> dict:
    return {"id": str(p.id), "display_name": p.display_name, "created_at": p.created_at}   # what the page shows
```

### `backend/dependency/line.py`
```python
"""Current player from `Authorization: Bearer <LINE ID token>` (yoii sends the raw LINE token on every call)."""
from fastapi import Depends, Header, HTTPException                   # FastAPI dependency
from sqlalchemy.orm import Session

from controller import line_auth, player                             # verify + upsert
from core.database import get_db                                     # session per request
from model.player import Player


def current_player(authorization: str = Header(""), db: Session = Depends(get_db)) -> Player:
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""   # strip "Bearer "
    if not token:
        raise HTTPException(401, detail={"code": "auth.no_token", "message": "請在 LINE 裡開啟"})
    try:
        sub, name = line_auth.who(token)                             # LINE says who this is
    except line_auth.NotSignedIn as e:
        raise HTTPException(e.status, detail={"code": "auth.line", "message": str(e)})
    return player.sign_in(db, sub, name)                             # create or refresh the player
```

### `backend/router/liff.py`、`backend/router/player.py`
```python
router = APIRouter(prefix="/liff", tags=["liff"])
@router.get("/config")                                               # the page asks which LIFF app to init
def config() -> dict:
    return {"liff_id": os.environ["LINE_LIFF_ID"]}                   # per environment, from envs/.env.<env>

router = APIRouter(tags=["player"])
@router.get("/me")                                                   # who am I (signs in on first call)
def me(p: Player = Depends(current_player)) -> dict:
    return player.view(p)
```

### `backend/migrations/versions/0001_player.py`
```sql
CREATE SCHEMA IF NOT EXISTS sys;                                     -- helper functions, as yoii 0005
CREATE OR REPLACE FUNCTION sys.now_ms() RETURNS bigint LANGUAGE sql STABLE
  AS $$ SELECT (extract(epoch FROM clock_timestamp()) * 1000)::bigint $$;
CREATE SCHEMA IF NOT EXISTS game;                                    -- game tables
CREATE TABLE game.player (
  id uuid PRIMARY KEY,                                               -- uuid7 from the app
  line_user_id text NOT NULL UNIQUE,                                 -- LINE "sub"
  display_name text,                                                 -- LINE name
  last_seen_at bigint,                                               -- unix ms
  created_at bigint NOT NULL DEFAULT sys.now_ms(),
  updated_at bigint NOT NULL DEFAULT sys.now_ms());
```

## 3. 前端主要程式

### `web/apps/maid/src/lib/liff.ts`（照 0050 的寫法，不裝 npm 套件，從 LINE 的 CDN 載入）
```ts
const SDK = 'https://static.line-scdn.net/liff/edge/2/sdk.js';       // official LIFF SDK v2
let ready: Promise<any> | null = null;                               // init once per page load

function loadSdk(): Promise<any> {                                   // inject <script>, resolve window.liff
  return new Promise((ok, fail) => {
    if ((window as any).liff) return ok((window as any).liff);
    const s = document.createElement('script');
    s.src = SDK; s.onload = () => ok((window as any).liff); s.onerror = () => fail(new Error('LIFF SDK'));
    document.head.appendChild(s);
  });
}

export async function idToken(): Promise<string> {                   // a valid LINE ID token, or throws
  ready ??= (async () => {
    const cfg = await fetch('/api/v1/liff/config').then((r) => r.json());   // LIFF ID from the API (per env)
    const liff = await loadSdk();
    await liff.init({ liffId: cfg.liff_id });
    return liff;
  })();
  const liff = await ready;
  if (!liff.isLoggedIn()) {                                          // outside LINE or not signed in yet
    if (sessionStorage.getItem('liff_login')) throw new Error('login');      // guard: never loop
    sessionStorage.setItem('liff_login', '1');
    liff.login({ redirectUri: location.href });                      // comes back to this page
    return new Promise(() => {});                                    // page is leaving
  }
  sessionStorage.removeItem('liff_login');
  return liff.getIDToken() as string;                                // needs LIFF scope "openid"
}
```

### `web/apps/maid/src/app/[locale]/page.tsx`
```tsx
'use client';                                                        // LIFF runs in the browser only
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';                         // texts from locales/zh-TW.json
import { api } from '@/lib/api';                                     // fetch + Bearer token + {code,message} errors

export default function Home() {
  const t = useTranslations('home');
  const [name, setName] = useState<string | null>(null);             // LINE name once signed in
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<{ display_name: string }>('/api/v1/me')                      // signs in on first call
      .then((me) => setName(me.display_name)).catch((e) => setErr(String(e.message ?? e)));
  }, []);
  if (err) return <main className="p-6 text-red-600">{t('error', { err })}</main>;
  if (!name) return <main className="p-6">{t('loading')}</main>;
  return <main className="p-6 text-xl">{t('welcome', { name })}</main>;     // 「歡迎，{name}」
}
```
其餘（`layout.tsx`、`i18n/request.ts`、`middleware.ts`、`next.config.js`、`package.json`）照 yoii `web/apps/site` 的寫法，
語言先固定 `zh-TW`（`defineRouting({ locales: ['zh-TW', 'en'], defaultLocale: 'zh-TW' })`）。

## 4. 上線到 dev 網址（要老闆同意，因為會動到別的專案或服務）
1. **Cloudflare**：在 yoii 的 tunnel 加一筆 DNS `mymaid-dev1.yoii.ai`（老闆在 Cloudflare 操作，步驟另給）。
2. **Caddy**（yoii 的 `docker/caddy/Caddyfile`，放在 catch-all 之前）：
   ```
   @mymaid host mymaid{$YOII_HOST_SUFFIX}.{$YOII_DOMAIN}
   handle @mymaid {
   	handle /api/* { reverse_proxy localhost:4800 }
   	handle /health { reverse_proxy localhost:4800 }
   	handle { reverse_proxy localhost:4900 { header_up -X-Forwarded-Proto } }
   }
   ```
   改完要重啟 yoii 的 caddy（老闆重啟）。
3. **兩個 systemd user 服務**：`myrealm-api`（uvicorn :4800 --reload）、`myrealm-web`（next dev :4900），照 yoii deploy.sh 的寫法。
4. **LINE Developers**：建立 LINE MINI App 頻道，Endpoint URL 填 `https://mymaid-dev1.yoii.ai/zh-TW`，Scope 勾 `openid`、`profile`；
   把 Channel ID 和 LIFF ID 放進 `envs/.env.dev`（`LINE_CHANNEL_ID`、`LINE_LIFF_ID`）。步驟另給，用 LINE 後台的中文選單。

## 5. 測試（「做好了」的定義）
- `backend/tests/test_me.py`：把 `line_auth.httpx.post` 換成假的，測 401（沒 token、假 token）、第一次建立玩家、第二次只更新；
  只動自己建的資料（用 line_user_id `test-<uuid>`），測完刪掉。
- 真機：老闆用手機 LINE 打開 LIFF 網址，看到「歡迎，<名字>」；我再從資料庫讀回那筆 player 確認。

## 6. 等老闆決定
1. **資料庫**：
   - (a) ai-02 用 docker 新開一個 Postgres（照 yoii 的 compose）
   - (b) 在 shared-pg（AWS RDS，gpu_mgmt 也在用）開一個新資料庫 `myrealm`
2. **dev 網址**：`mymaid-dev1.yoii.ai` 可以嗎？
3. **語言**：先只做繁中（en 只留空架子）可以嗎？
4. **LINE 頻道**：用「LINE MINI App」頻道（之後上架用同一個），還是先用「LINE Login」頻道加 LIFF 測試？
