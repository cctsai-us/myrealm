# 提案：myrealm 後台網站（2026-11-23，等老闆說「可以」才寫入）

老闆已決定：網址 `mymaid-admin-dev1.yoii.ai`（1a）；登入放在 Cloudflare Access 後面，只給老闆與營運人員（2a）。
DNS、Access application、Caddyfile 由 yoii-a0 在老闆同意後處理；yoii-caddy 重啟由老闆執行。

## 架構
- 網頁：`web/apps/admin`（Next.js 16＋next-intl，照 `web/apps/maid` 與 yoii `platform-admin`），本機 `127.0.0.1:5000`。
- API：共用 `myrealm-api`（:4800）的 `/api/v1/admin/*`。Caddy 把 `mymaid-admin-dev1` 的 `/api/*` 送 4800、其餘送 5000 → 同一個網址，不用 CORS。
- 登入：Cloudflare Access（一次性 PIN，允許名單 = yoii 的 OPERATOR_ACCESS_EMAILS）。後端驗 `Cf-Access-Jwt-Assertion`
  （公鑰 `https://yoii-01.cloudflareaccess.com/cdn-cgi/access/certs`，檢查 aud、iss、到期）；程式用的 `X-Admin-Key` 保留。
- 第一階段兩頁：**女僕素材核准**、**女僕池**。之後：服裝、玩家、積分徽章排行榜、禁用詞、系統設定。
- 文字四種語言：zh-TW（主）、zh-CN、en、ja（待老闆確認是哪四種；yoii platform-admin 目前是 zh-TW、zh-CN、en）。

## 檔案
| # | 檔案 | 動作 |
|---|---|---|
| 1 | `backend/dependency/admin.py` | 改：接受 Access JWT 或 X-Admin-Key |
| 2 | `backend/requirements.txt` | 加 `PyJWT[crypto]==2.10.1` |
| 3 | `envs/.env.dev`（由程式寫入，不顯示） | 加 `CF_ACCESS_TEAM_DOMAIN`、`CF_ACCESS_AUD`（AUD 等 yoii-a0 建好 application 後給） |
| 4 | `backend/tests/test_admin_access.py` | 新增：自己簽的測試 JWT，驗對、錯 aud、過期、沒帶 |
| 5 | `web/apps/admin/`（package.json、next.config、i18n、layout、兩頁） | 新增 |
| 6 | `~/.config/systemd/user/myrealm-admin.service` | 新增；老闆執行 `systemctl --user enable --now myrealm-admin` |

## 1. `backend/dependency/admin.py`
```python
"""Admin calls: a Cloudflare Access login (the admin site, Cf-Access-Jwt-Assertion) or X-Admin-Key = ADMIN_KEY (scripts)."""
import hmac                                                           # constant-time key compare
import os                                                             # settings from the env file

import jwt                                                            # PyJWT: verify the Access token
from fastapi import Header, HTTPException                             # header input, 401

_jwks: jwt.PyJWKClient | None = None                                  # Access public keys, cached by PyJWKClient


def _access_email(token: str) -> str | None:
    """The signed-in operator's email if the Access token is valid for this application, else None."""
    global _jwks
    team, aud = os.getenv("CF_ACCESS_TEAM_DOMAIN", ""), os.getenv("CF_ACCESS_AUD", "")   # e.g. yoii-01.cloudflareaccess.com
    if not (token and team and aud):                                  # not configured or no token: not an Access login
        return None
    _jwks = _jwks or jwt.PyJWKClient(f"https://{team}/cdn-cgi/access/certs")             # fetched once, keys cached
    try:
        key = _jwks.get_signing_key_from_jwt(token).key               # the key that signed this token
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=aud, issuer=f"https://{team}")  # sig, aud, iss, exp
        return claims.get("email")                                    # who signed in (for audit logs)
    except jwt.PyJWTError:                                            # bad, expired or foreign token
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
```

## 5. `web/apps/admin`（主要檔案）
```jsonc
// package.json — same stack as web/apps/maid; port 5000
{ "name": "@myrealm/admin", "private": true,
  "scripts": { "dev": "next dev -H localhost -p 5000", "build": "next build", "start": "next start -H localhost -p 5000" },
  "dependencies": { "next": "^16.4.6", "next-intl": "^4.14.10", "react": "^19.2.0", "react-dom": "^19.2.0" } }
```
```ts
// src/lib/api.ts — same-origin calls; Cloudflare Access adds its cookie/header, so no key in the browser
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api/v1/admin${path}`, { ...init, headers: { 'Content-Type': 'application/json', ...init?.headers } });  // same host as the page
  if (!r.ok) throw new Error((await r.json().catch(() => ({})))?.detail?.message ?? r.statusText);  // show the API's own message
  return r.json() as Promise<T>;                                      // typed result
}
```
```tsx
// src/app/[locale]/assets/page.tsx — 女僕素材核准：待審清單、放大看、核准或退回（附原因）
'use client';
import { useEffect, useState } from 'react';                          // state + load on open
import { useTranslations } from 'next-intl';                          // all text from locale files (4 languages)
import { api } from '@/lib/api';                                      // same-origin admin API

type Asset = { id: string; kind: string; status: string; maid_id?: string; created_at: number; review_note?: string };

export default function AssetsPage() {
  const t = useTranslations('assets');                                // no hard-coded strings
  const [status, setStatus] = useState('pending');                    // filter: pending | approved | rejected
  const [rows, setRows] = useState<Asset[]>([]);                      // the list
  const [note, setNote] = useState('');                               // reason for a rejection
  const load = () => api<Asset[]>(`/assets?status=${status}&limit=200`).then(setRows);   // GET /admin/assets
  useEffect(() => { load(); }, [status]);                             // reload when the filter changes
  const review = (id: string, action: 'approve' | 'reject') =>       // POST /admin/assets/{id}/approve|reject
    api(`/assets/${id}/${action}`, { method: 'POST', body: JSON.stringify({ note }) }).then(load);
  return (
    <main className="p-4">
      <select value={status} onChange={e => setStatus(e.target.value)}>
        {['pending', 'approved', 'rejected'].map(s => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
      </select>
      <input placeholder={t('note')} value={note} onChange={e => setNote(e.target.value)} />
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        {rows.map(a => (
          <figure key={a.id}>
            <img src={`/api/v1/admin/assets/${a.id}/file`} alt="" className="w-full" />   {/* new admin route: serves any status */}
            {a.status === 'pending' && <>
              <button onClick={() => review(a.id, 'approve')}>{t('approve')}</button>
              <button onClick={() => review(a.id, 'reject')}>{t('reject')}</button>
            </>}
          </figure>))}
      </div>
    </main>);
}
```
- 需要在後端加一條 `GET /api/v1/admin/assets/{id}/file`（後台可看任何狀態的檔案；玩家端仍只看已核准）。
- 女僕池頁 `src/app/[locale]/maids/page.tsx`：`GET /admin/maids?state=...` 表格（登錄編號、原型、外觀摘要、狀態、被哪位玩家選走），寫法同上。

## 6. `myrealm-admin.service`
```ini
[Unit]
Description=myrealm admin site (Next.js, 127.0.0.1:5000)
[Service]
WorkingDirectory=%h/dev/myrealm/web/apps/admin
ExecStart=/usr/bin/env npm run start
Restart=on-failure
[Install]
WantedBy=default.target
```

## 驗證（建好當天，走真實網域）
1. 沒登入開 `https://mymaid-admin-dev1.yoii.ai` → Access 登入頁。
2. 允許名單外的 email → 拒絕。
3. 老闆登入 → 看到待審素材；核准一張自己建立的測試素材 → 從 DB 讀回 status=approved。
4. 直接打 `/api/v1/admin/assets` 不帶 Access、不帶金鑰 → 401。
5. 後端測試全過（可丟棄的測試資料庫）。

## 要老闆決定
1. 這份程式可以寫入嗎？
2. 四種語言是哪四種？（提案：zh-TW、zh-CN、en、ja）
