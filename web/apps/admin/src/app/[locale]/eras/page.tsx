'use client';
// 時代: every era (appendix order) with what its stored era.json holds; one import action; edit -> the era's details.
import Link from 'next/link';                                        // edit link
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';                                    // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';
import Pager, { pageOf, usePageSize } from '@/components/Pager';                  // 後台 › 時代

type T = { zh?: string | null } & Name;                              // old {zh} names + 4-language names
type Counts = { sites: number; events: number; maids: number; figures: number; rifts: number; weapons: number };
type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; counts: Counts | null };
type Result = { imported: { code: string }[]; skipped: { code: string; why: string }[] };

export default function ErasPage() {
  const t = useTranslations('eras');                                 // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // all eras
  const [busy, setBusy] = useState(false);                           // import running
  const [msg, setMsg] = useState('');
  const size = usePageSize();
  const [page, setPage] = useState(0);                                // last result / error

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
      <table className="mt-2 w-fit bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>{['no', 'name', 'years', 'region', 'stored', ''].map((c) => <th key={c} className="border-b p-2">{c && t(c)}</th>)}</tr>
        </thead>
        <tbody>
          {pageOf(eras, page, size).map((e) => (
            <tr key={e.id} className="border-b">
              <td className="p-2">{e.no}</td>
              <td className="p-2">{/* 4 languages first, old {zh} as fallback */}{loc(e.name, locale) || String(e.name.zh ?? '')}</td>
              <td className="p-2">{e.years}</td>
              <td className="p-2">{e.region_zh}</td>
              <td className="p-2">{e.counts ? t('counts', e.counts) : t('notImported')}</td>
              <td className="p-2"><Link href={`/${locale}/eras/${e.code}`}
                  className="rounded border px-3 py-1 hover:bg-slate-100">{t('edit')}</Link>
                <Link href={`/${locale}/eras/${e.code}/characters`}                  // owner 12-01: this era's characters
                  className="ml-2 rounded border px-3 py-1 hover:bg-slate-100">{t('characters')}</Link></td>
            </tr>))}
        </tbody>
      </table>
      <Pager page={page} size={size} total={eras.length} onPage={setPage} />
    </div>
  );
}
