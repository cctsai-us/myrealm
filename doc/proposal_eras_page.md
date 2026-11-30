# 提案：選單只有「時代」→ 時代列表＋匯入 → 每一列「編輯」進細節（myrealm_05，2026-11-28，等老闆 OK）
老闆 11-28：「ONLY ERAS MENU. CLICK TO SEE ERA LIST AND IMPORT BUTTON. FOR EACH ON THE LIST THERE IS EDIT」「TO GO TO DETAILS」

## 畫面 `/{locale}/eras`
```
後台 › 時代                                                                [匯入]
┌────┬──────────────┬──────┬──────┬──────────────────────────────────────────────┬────────┐
│ No │ 時代          │ 年份 │ 地區 │ DB 裡的 era.json                               │        │
│ 11 │ 本能寺之變     │ 1582 │ 日本 │ 地點 10、Event 50、女僕 50、人物 40、Rift 50、武器 14 │ [編輯] │
│  1 │ 西漢・昭君出塞 │ 前33 │ 中國 │ 尚未匯入                                        │ [編輯] │
└────┴──────────────┴──────┴──────┴──────────────────────────────────────────────┴────────┘
```
- [匯入]（一個）：後端讀 `backend/data/eras/*/era.json` 裡每一個新格式（有 universe）的檔，各自整份存進 game.era.data；
  回報匯入了哪些、跳過哪些（舊格式），畫面重讀。
- [編輯]（每一列）：連到 `/{locale}/eras/<code>`，這個時代的細節（細節頁另外提案）。

## 檔案
| # | 檔案 | 新／改 |
|---|---|---|
| 1 | `/home/cctsai/dev/myrealm/backend/controller/era.py` | 改：era_view 多回 counts；加 import_all |
| 2 | `/home/cctsai/dev/myrealm/backend/router/era.py` | 改：加 POST /eras/import（放在 PUT /eras/{code} 之前） |
| 3 | `/home/cctsai/dev/myrealm/web/apps/admin/src/app/[locale]/layout.tsx` | 改：選單拿掉「時代・地點・Event」「主要人物」，加「時代」 |
| 4 | `/home/cctsai/dev/myrealm/web/apps/admin/src/app/[locale]/eras/page.tsx` | 新：時代列表 |
| 5 | `/home/cctsai/dev/myrealm/web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,ja,en}.json` | 改：選單與列表的字 |
（舊的 sites、figures 頁先不刪，只是不在選單上。）

## 1. controller/era.py
```python
import json                                                          # era.json files
from pathlib import Path                                             # backend/data/eras

ERA_DIR = Path(__file__).resolve().parents[1] / "data" / "eras"      # backend/data/eras/<code>/era.json


def _counts(d: dict) -> dict:
    """What one stored era.json holds, for the list."""
    u = d.get("universe") or {}                                      # race, maid, rift, figure, weapon
    sites = d.get("sites") or []                                     # sites with their events
    return {"sites": len(sites), "events": sum(len(s.get("events") or []) for s in sites),
            "maids": len((u.get("maid") or {}).get("list") or []), "figures": len(u.get("figure") or []),
            "rifts": len((u.get("rift") or {}).get("list") or []), "weapons": len(u.get("weapon") or [])}


def era_view(e: Era) -> dict:
    return {"id": str(e.id), "sid": e.sid, "code": e.code, **{k: getattr(e, k) for k in ERA_FIELDS},   # every field
            "counts": _counts(e.data) if e.data else None, "updated_at": e.updated_at}   # None: not imported yet


def import_all(db) -> dict:
    """Import action: every backend/data/eras/<code>/era.json in the new format (templates/era.json) is stored whole
    in game.era.data of the era with that code (as sent, 11-28: 3). Old-format files and unknown codes are skipped."""
    done, skipped = [], []                                           # what happened, for the page
    for f in sorted(ERA_DIR.glob("*/era.json")):                     # one file per era folder
        code = f.parent.name                                         # folder name = game.era.code
        data = json.loads(f.read_text(encoding="utf-8"))             # the whole era
        if "universe" not in data:                                   # the old format
            skipped.append({"code": code, "why": "old"})
            continue
        try:
            done.append(put_data(db, code, data))                    # same store as PUT /eras/{code}/data
        except AppError:                                             # no era with this code in the DB
            skipped.append({"code": code, "why": "no_era"})
    return {"imported": done, "skipped": skipped}
```
## 2. router/era.py（放在 `@admin_router.put("/eras/{code}")` 之前，"import" 才不會被當成 code）
```python
@admin_router.post("/eras/import")                                   # import action: repo era.json files -> game.era.data
def import_eras(db: Session = Depends(get_db)) -> dict:
    return era.import_all(db)
```
## 3. layout.tsx
```diff
-  { key: 'sites', href: '/sites', ready: true },                     // 時代・地點・Event (era -> site -> event)
-  { key: 'figures', href: '/figures', ready: true },                 // 主要人物 (spec 1-3)
+  { key: 'eras', href: '/eras', ready: true },                       // 時代: the only era menu (list, import, edit)
```
## 4. eras/page.tsx
```tsx
'use client';
// 時代: every era (appendix order) with what its stored era.json holds; one import action; edit -> the era's details.
import Link from 'next/link';                                        // edit link
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';                                    // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代

type T = { zh?: string | null };
type Counts = { sites: number; events: number; maids: number; figures: number; rifts: number; weapons: number };
type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; counts: Counts | null };
type Result = { imported: { code: string }[]; skipped: { code: string; why: string }[] };

export default function ErasPage() {
  const t = useTranslations('eras');                                 // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // all eras
  const [busy, setBusy] = useState(false);                           // import running
  const [msg, setMsg] = useState('');                                // last result / error

  const load = () => api<Era[]>('/eras').then(setEras).catch((e) => setMsg(e.message));   // read the list
  useEffect(() => { load(); }, []);                                  // once

  const doImport = () => {                                           // the one import action
    setBusy(true); setMsg('');                                       // show it is running
    api<Result>('/eras/import', { method: 'POST' })
      .then((r) => setMsg(t('imported', { done: r.imported.map((x) => x.code).join('、') || '—',
                                          skipped: r.skipped.length })))   // what was imported / skipped
      .catch((e) => setMsg(e.message))                               // the API's message
      .finally(() => { setBusy(false); load(); });                   // read the list again
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <Breadcrumbs items={[{ label: t('title') }]} />
        <button disabled={busy} onClick={doImport}
                className="rounded bg-slate-800 px-3 py-1 text-sm text-white disabled:opacity-50">
          {busy ? t('importing') : t('import')}</button>
      </div>
      {msg && <div className="my-2 rounded bg-slate-100 p-2 text-sm">{msg}</div>}
      <table className="mt-2 w-full bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>{['no', 'name', 'years', 'region', 'stored', ''].map((c) => <th key={c} className="border-b p-2">{c && t(c)}</th>)}</tr>
        </thead>
        <tbody>
          {eras.map((e) => (
            <tr key={e.id} className="border-b">
              <td className="p-2">{e.no}</td>
              <td className="p-2">{e.name.zh}</td>
              <td className="p-2">{e.years}</td>
              <td className="p-2">{e.region_zh}</td>
              <td className="p-2">{e.counts ? t('counts', e.counts) : t('notImported')}</td>
              <td className="p-2"><Link href={`/${locale}/eras/${e.code}`}
                  className="rounded border px-3 py-1 hover:bg-slate-100">{t('edit')}</Link></td>
            </tr>))}
        </tbody>
      </table>
    </div>
  );
}
```
## 5. 語系（zh-TW；zh-CN、ja、en 同樣的 key）
```json
"menu": { "eras": "時代" },
"eras": { "title": "時代", "no": "No", "name": "時代", "years": "年份", "region": "地區", "stored": "DB 裡的 era.json",
  "counts": "地點 {sites}、Event {events}、女僕 {maids}、人物 {figures}、Rift {rifts}、武器 {weapons}",
  "notImported": "尚未匯入", "import": "匯入", "importing": "匯入中…", "edit": "編輯",
  "imported": "已匯入：{done}；跳過 {skipped} 個（舊格式或 DB 沒有這個時代）" }
```
