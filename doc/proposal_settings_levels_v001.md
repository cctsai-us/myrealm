# 提案：等級點數範圍與 Rift 等級分布放進設定，在管理網站管理 v0.01（2026-11-27）

## 1. 三個設定（DB `game.setting`）
用現有的 API 寫入：`PUT /admin/settings/{key}`。同一份內容也加進 `script/seed/settings.json`，重灌資料時會一起寫進去。

`level_stat_ranges`：女僕和 Rift 共用
```json
{"grades": {"1": "E", "2": "D", "3": "C", "4": "B", "5": "A"},
 "stats": {"strength":     {"1": [0, 100], "2": [0, 100], "3": [0, 100], "4": [0, 100], "5": [0, 100]},
           "intelligence": {"1": [0, 100], "2": [0, 100], "3": [0, 100], "4": [0, 100], "5": [0, 100]},
           "endurance":    {"1": [0, 100], "2": [0, 100], "3": [0, 100], "4": [0, 100], "5": [0, 100]}}}
```
- 三項分別是力量、智慧、耐力。

`stamina_initial`：女僕和 Rift 產生時的 stamina（戰鬥體力，範圍 0～100，一天之中會變動）
```json
60
```

`rift_level_dist`：每個時代一份
```json
{"default": {"1": 25, "2": 13, "3": 7, "4": 4, "5": 1}}
```
- 某個時代要不同的分布，就加一個以時代代碼為 key 的項目，例如 `"honnoji_1582": {...}`；沒有寫的時代用 `default`。

## 2. 管理網站的「設定」頁（現在選單裡有這一項，但還沒做）
| 檔案 | 改什麼 |
|---|---|
| `web/apps/admin/src/app/[locale]/settings/page.tsx` | 新增：列出所有設定，每個值用 JSON 文字框編輯，按「儲存」送 `PUT /admin/settings/{key}` |
| `web/apps/admin/src/app/[locale]/layout.tsx` | `settings` 那一行改成 `href: '/settings', ready: true` |
| `web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,ja,en}.json` | 加上頁面用到的文字 |

```tsx
'use client';
// 設定: every row of game.setting; edit the JSON value and save (PUT /admin/settings/{key}).
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type Row = { key: string; value: unknown; note?: string | null };    // one setting

export default function SettingsPage() {
  const t = useTranslations('settings');                             // labels
  const [rows, setRows] = useState<Row[]>([]);                       // all settings
  const [txt, setTxt] = useState<Record<string, string>>({});        // JSON text per key
  const [msg, setMsg] = useState('');                                // saved / error

  const load = useCallback(() => {                                   // read every setting
    api<Row[]>('/settings').then((r) => {
      setRows(r);                                                    // list
      setTxt(Object.fromEntries(r.map((x) => [x.key, JSON.stringify(x.value, null, 1)])));   // boxes
    }).catch((e) => setMsg(e.message));
  }, []);
  useEffect(() => { load(); }, [load]);                              // on open

  const save = async (key: string) => {                              // one setting back to the DB
    let value: unknown;
    try { value = JSON.parse(txt[key]); } catch { setMsg(t('badJson', { key })); return; }   // never send broken JSON
    try {
      await api(`/settings/${encodeURIComponent(key)}`, { method: 'PUT', body: JSON.stringify({ value }) });
      setMsg(t('saved', { key })); load();                           // read back from the DB
    } catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div className="space-y-4">
      <Breadcrumbs items={[{ label: t('title') }]} />
      {msg && <p className="text-sm text-slate-600">{msg}</p>}
      {rows.map((r) => (
        <div key={r.key} className="rounded border p-3 space-y-2">
          <div className="font-mono text-sm">{r.key}</div>
          {r.note && <div className="text-xs text-slate-500">{r.note}</div>}
          <textarea className="w-full font-mono text-xs border rounded p-2" rows={8}
                    value={txt[r.key] ?? ''} onChange={(e) => setTxt({ ...txt, [r.key]: e.target.value })} />
          <button className="rounded bg-slate-800 px-3 py-1 text-white text-sm" onClick={() => save(r.key)}>{t('save')}</button>
        </div>
      ))}
    </div>
  );
}
```
i18n（zh-TW）：`"settings": {"title": "設定", "save": "儲存", "saved": "已儲存 {key}", "badJson": "{key} 的 JSON 格式不對"}`

## 3. 驗證
1. 用 API 寫入三個設定，再用 GET 讀回來比對，內容要完全一樣。
2. 在 dev 網域的管理網站開「設定」頁：改一個值、按儲存，再用 API 讀回來確認，最後改回原值。
