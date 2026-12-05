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
type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; counts: Counts | null; published: boolean };   // published: owner 12-04 toggle
type Result = { imported: { code: string; sites: number; events: number }[]; skipped: { code: string; why: string }[]; diff?: string[] };   // diff: owner 12-03

export default function ErasPage() {
  const t = useTranslations('eras');                                 // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // all eras
  const [busy, setBusy] = useState(false);                           // import running
  const [msg, setMsg] = useState('');                                // list load error
  const [res, setRes] = useState<Record<string, string>>({});        // owner 12-02: result per era code, shown in its row
  const size = usePageSize();
  const [page, setPage] = useState(0);                                // last result / error

  const load = () => api<Era[]>('/eras').then(setEras).catch((e) => setMsg(e.message));   // read the list
  useEffect(() => { load(); }, []);                                  // once

  const toggle = (e: Era) => api(`/eras/${e.code}/published`, { method: 'PUT', headers: { 'Content-Type': 'application/json' },   // owner 12-04: era publish toggle
    body: JSON.stringify({ on: !e.published }) }).then(load).catch((x) => setMsg(x.message));   // read the list again

  const doImport = (code: string) => {                               // owner 12-02: this row's era only
    setBusy(true); setRes((o) => ({ ...o, [code]: t('importing') })); // this row shows it is running
    const at = new Date().toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' });   // when it was pressed
    api<Result>(`/eras/${code}/import`, { method: 'POST' })          // one era
      .then((r) => setRes((o) => ({ ...o, [code]: `${at} ` + (r.imported[0]
          ? t('rowImported', { sites: r.imported[0].sites, events: r.imported[0].events })   // sites / events stored
            + (r.diff?.length ? `｜${r.diff.join('；')}` : '')          // owner 12-03: what changed, e.g. style：改了；人物：改 1（李肅）
          : t('rowSkipped', { why: t(`why_${r.skipped[0]?.why}`) })) })))  // old format
      .catch((e) => setRes((o) => ({ ...o, [code]: `${at} ${e.message}` })))   // the API's message
      .finally(() => { setBusy(false); load(); });                   // read the list again
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <Breadcrumbs />
      </div>
      {msg && <div className="my-2 rounded bg-slate-100 p-2 text-sm">{msg}</div>}
      <table className="mt-2 w-fit bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>{['no', 'name', 'years', 'region', 'stored', 'published', '', 'result'].map((c) => <th key={c} className="border-b p-2">{c && t(c)}</th>)}</tr>
        </thead>
        <tbody>
          {pageOf(eras, page, size).map((e) => (
            <tr key={e.id} className="border-b">
              <td className="p-2">{e.no}</td>
              <td className="p-2">{/* 4 languages first, old {zh} as fallback */}{loc(e.name, locale) || String(e.name.zh ?? '')}</td>
              <td className="p-2">{e.years}</td>
              <td className="p-2">{e.region_zh}</td>
              <td className="p-2">{e.counts ? t('counts', e.counts) : t('notImported')}</td>
              <td className="p-2">{/* owner 12-04: publish toggle */}<button onClick={() => toggle(e)} role="switch" aria-checked={e.published}
                className={`relative h-5 w-9 rounded-full ${e.published ? 'bg-emerald-600' : 'bg-slate-300'}`}>
                <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-all ${e.published ? 'left-[18px]' : 'left-0.5'}`} /></button></td>
              <td className="p-2"><Link href={`/${locale}/eras/${e.code}`}
                  className="rounded border px-3 py-1 hover:bg-slate-100">{t('edit')}</Link>
                <Link href={`/${locale}/eras/${e.code}/characters`}                  // owner 12-01: this era's characters
                  className="ml-2 rounded border px-3 py-1 hover:bg-slate-100">{t('characters')}</Link>
                <button disabled={busy} onClick={() => doImport(e.code)}             // owner 12-02: this era only
                  className="ml-2 rounded border px-3 py-1 hover:bg-slate-100 disabled:opacity-50">{busy ? t('importing') : t('import')}</button></td>
              <td className="p-2">{/* this era's last import */}{res[e.code] ?? ''}</td>
            </tr>))}
        </tbody>
      </table>
      <Pager page={page} size={size} total={eras.length} onPage={setPage} />
    </div>
  );
}
