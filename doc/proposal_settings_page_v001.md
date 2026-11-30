# 提案：管理網站「系統設定」頁 v0.01（2026-11-27，等老闆說 OK 才寫入）

只改前端。後端不動：`GET /admin/settings`、`PUT /admin/settings/{key}` 已經存在，而且符合 MVC
（router → `controller/setting.py` → `SettingRepo`；controller 不 import DB）。

## 改的檔案
| # | 檔案 | 動作 |
|---|---|---|
| 1 | `web/apps/admin/src/app/[locale]/settings/page.tsx` | 新增 |
| 2 | `web/apps/admin/src/app/[locale]/layout.tsx` 第 20 行 | 改：選單「系統設定」變成可點 |
| 3 | `web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,ja,en}.json` | 加 `settings` 區塊（4 種語言） |

跟 `proposal_settings_levels_v001.md` 的版本差一點：儲存時把原本的 note 一起送回去。
原因：`SettingRepo.put`（`backend/model/chat.py:51`）會把 note 一起覆寫，只送 value 的話，存一次 note 就會變成空的。

## 1. `settings/page.tsx`（新增）
```tsx
'use client';                                                        // runs in the browser (state, clicks)
// 系統設定: every row of game.setting; edit the JSON value and save (PUT /admin/settings/{key}).
import { useCallback, useEffect, useState } from 'react';            // state + load on open
import { useTranslations } from 'next-intl';                         // all text from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 系統設定

type Row = { key: string; value: unknown; note: string | null; updated_at: number };   // shape of controller/setting.view()

export default function SettingsPage() {
  const t = useTranslations('settings');                             // page labels
  const m = useTranslations('menu');                                 // page title = the menu label
  const [rows, setRows] = useState<Row[]>([]);                       // every setting, as the DB holds it
  const [txt, setTxt] = useState<Record<string, string>>({});        // JSON text in each box, by key
  const [msg, setMsg] = useState('');                                // last result: saved / error

  const load = useCallback(() => {                                   // read every setting from the API
    api<Row[]>('/settings').then((r) => {
      setRows(r);                                                    // the list (sorted by key in SettingRepo.all)
      setTxt(Object.fromEntries(r.map((x) => [x.key, JSON.stringify(x.value, null, 1)])));   // one box per key
    }).catch((e) => setMsg((e as Error).message));                   // the API's own error message
  }, []);
  useEffect(() => { load(); }, [load]);                              // load once when the page opens

  const save = async (r: Row) => {                                   // write one setting back
    let value: unknown;                                              // parsed JSON from the box
    try { value = JSON.parse(txt[r.key]); }                          // must be valid JSON
    catch { setMsg(t('badJson', { key: r.key })); return; }          // never send broken JSON
    try {
      await api(`/settings/${encodeURIComponent(r.key)}`, {         // PUT /admin/settings/{key}
        method: 'PUT',
        body: JSON.stringify({ value, note: r.note }),               // keep the existing note (put() overwrites it)
      });
      setMsg(t('saved', { key: r.key }));                            // tell the operator
      load();                                                        // show what the DB now holds
    } catch (e) { setMsg((e as Error).message); }                    // the API's own error message
  };

  return (
    <div className="space-y-4">
      <Breadcrumbs items={[{ label: m('settings') }]} />            {/* 後台 › 系統設定 */}
      {msg && <p className="text-sm text-slate-600">{msg}</p>}       {/* last save result */}
      {rows.map((r) => (
        <div key={r.key} className="space-y-2 rounded border bg-white p-3">        {/* one card per setting */}
          <div className="font-mono text-sm">{r.key}</div>                         {/* the key, as stored */}
          {r.note && <div className="text-xs text-slate-500">{r.note}</div>}      {/* note from the DB */}
          <textarea className="w-full rounded border p-2 font-mono text-xs"
                    rows={Math.min(20, (txt[r.key] ?? '').split('\n').length + 1)}   // fit the content, max 20 lines
                    value={txt[r.key] ?? ''}
                    onChange={(e) => setTxt({ ...txt, [r.key]: e.target.value })} />  {/* edit only this key */}
          <button className="rounded bg-slate-800 px-3 py-1 text-sm text-white"
                  onClick={() => save(r)}>{t('save')}</button>                    {/* save this one setting */}
        </div>
      ))}
    </div>
  );
}
```

## 2. `layout.tsx` 第 20 行
```ts
  { key: 'settings', href: '/settings', ready: true },               // 系統設定: game.setting editor
```

## 3. 語系檔（加在最外層，跟 `menu`、`assets` 同層）
```jsonc
// zh-TW.json
"settings": { "save": "儲存", "saved": "已儲存 {key}", "badJson": "{key} 的 JSON 格式不對" }
// zh-CN.json
"settings": { "save": "保存", "saved": "已保存 {key}", "badJson": "{key} 的 JSON 格式不对" }
// ja.json
"settings": { "save": "保存", "saved": "{key} を保存しました", "badJson": "{key} の JSON 形式が正しくありません" }
// en.json
"settings": { "save": "Save", "saved": "Saved {key}", "badJson": "{key}: invalid JSON" }
```

## 驗證（走 dev 網域 `https://mymaid-admin-dev1.yoii.ai`）
1. 左邊選單「系統設定」可以點；頁面列出的 key 和 `GET /api/v1/admin/settings` 的完全一樣。
2. 4 種語言各開一次，文字都對。
3. 選 `stamina_initial`：60 改成 61 → 儲存 → 用 API 讀回 value = 61、note 跟改之前一樣 → 改回 60 → 再讀回確認。
4. 故意打錯 JSON → 出現「JSON 格式不對」，用 API 讀回確認值沒有被改動。
