'use client';
// 時代・地點・Event: pick an era (27, appendix order; eras without sites are greyed), list its sites with live counts.
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page

type T = { zh?: string | null; en?: string | null };
type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; summary: T; women: T };
type Site = { id: string; code: string; era_id: string; no: number; name: T; date: { from?: string; to?: string };
              summary: T; live: boolean; event_count: number; event_live: number };

export default function SitesPage() {
  const t = useTranslations('era');                                  // labels
  const locale = useLocale();                                        // for links
  const [eras, setEras] = useState<Era[]>([]);                       // all eras
  const [sites, setSites] = useState<Site[]>([]);                    // all sites
  const [cur, setCur] = useState('');                                // chosen era id
  const [error, setError] = useState('');                            // last API error

  useEffect(() => {                                                  // read both lists once
    Promise.all([api<Era[]>('/eras'), api<Site[]>('/sites')])
      .then(([e, s]) => {
        setEras(e); setSites(s);                                     // both lists
        const want = new URLSearchParams(window.location.search).get('era');   // ?era=<code> from a breadcrumb
        setCur(e.find((x) => x.code === want)?.id ?? s[0]?.era_id ?? e[0]?.id ?? '');   // that era, else the first with sites
      })
      .catch((e) => setError(e.message));
  }, []);

  const era = eras.find((e) => e.id === cur);                        // shown era
  const rows = sites.filter((s) => s.era_id === cur);                // its sites
  const has = (id: string) => sites.some((s) => s.era_id === id);    // era has sites?

  return (
    <div>
    <Breadcrumbs extra={[{ label: t('title'), href: '/sites' }, ...(era ? [{ label: era.name.zh ?? era.code }] : [])]} />
    <div className="grid gap-4 md:grid-cols-[240px_1fr]">
      <nav className="space-y-1 text-sm">
        <h1 className="mb-2 text-lg font-bold">{t('title')}</h1>
        {eras.map((e) => (
          <button key={e.id} onClick={() => setCur(e.id)}
                  className={`block w-full rounded px-2 py-1 text-left ${e.id === cur ? 'bg-slate-800 text-white' : has(e.id) ? 'bg-white border' : 'text-slate-400'}`}>
            {e.no}. {e.name.zh} <span className="text-xs">{e.years}</span>
          </button>))}
      </nav>
      <div className="space-y-3 text-sm">
        {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
        {era && <div className="rounded border bg-white p-3">
          <div className="font-bold">{era.name.zh}（{era.region_zh}，{era.years}）</div>
          <div>{era.summary.zh}</div>
          <div className="text-slate-500">{t('women')}：{era.women.zh}</div>
          <div className="text-xs text-slate-400">{t('eraHint')}</div>
        </div>}
        <table className="w-full bg-white">
          <thead className="text-left text-slate-500">
            <tr>{['no', 'name', 'date', 'summary', 'events', 'status'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.id} className="border-b">
                <td className="p-2">{s.no}</td>
                <td className="p-2"><Link href={`/${locale}/sites/${s.id}`} className="text-blue-700 underline">{s.name.zh}</Link></td>
                <td className="p-2">{s.date.from}{s.date.to && s.date.to !== s.date.from ? `–${s.date.to}` : ''}</td>
                <td className="p-2">{s.summary.zh}</td>
                <td className="p-2">{t('eventCount', { live: s.event_live, n: s.event_count })}</td>
                <td className="p-2">{s.live ? t('isLive') : t('offline')}</td>
              </tr>))}
          </tbody>
        </table>
        {era && rows.length === 0 && <div className="text-slate-500">{t('noSites')}</div>}
      </div>
    </div>
    </div>
  );
}
