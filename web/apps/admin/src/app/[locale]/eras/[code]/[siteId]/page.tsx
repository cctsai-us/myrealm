'use client';
// One site of an era: edit name / summary / letter (PATCH /eras/{code}/nodes/{site_id}, repo era.json first), list its events.
import { useEffect, useState } from 'react';                         // data state
import Link from 'next/link';                                        // event links
import { useParams } from 'next/navigation';                         // [code], [siteId]
import { useLocale, useTranslations } from 'next-intl';              // locale + labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代 › <era> › <site>
import TextField, { type T4 } from '@/components/TextField';         // 4-language field
import { COLS, cell, evStatus, riftEvents } from '@/lib/eventStatus';   // owner 12-01: what each scene needs, shared with the era page

type Pg = { kind?: string; status?: string; figure_ids?: string[]; scene?: { asset_id?: string } };   // one scene page
type Ev = { id: string; title: Name; status?: string; letter?: T4; date?: { from?: string; to?: string }; pages: Pg[] };
type Site = { id: string; name: T4; summary: T4; letter: T4; date?: { calendar?: string; from?: string; to?: string }; events: Ev[] };
type Era = { name: Name; year: number; sites: Site[]; universe?: { rift?: { list?: { event_id?: string | null }[] } } };

export default function SitePage() {
  const { code, siteId } = useParams<{ code: string; siteId: string }>();   // URL ids
  const t = useTranslations('eraDetail');                            // labels
  const locale = useLocale();                                        // for names and links
  const [d, setD] = useState<Era | null>(null);                      // the era.json
  const [err, setErr] = useState('');                                // API error
  const load = () => api<Era>(`/eras/${code}/data`).then(setD).catch((e) => setErr(e.message));   // (re)read
  useEffect(() => { load(); }, [code]);                              // once per era
  const s = d?.sites.find((x) => x.id === siteId);                   // this site
  if (!d || !s) return <div className="p-4">{err || '…'}</div>;      // loading / error / unknown id
  const rifts = riftEvents(d.universe?.rift?.list);                 // events that have their rift
  const evst = (e: Ev) => evStatus(e, rifts);                        // draft / review / published / unpublished
  const bg = (v: boolean | null) => (v === null ? 'bg-slate-100 text-slate-400' : v ? 'bg-green-600 text-white' : 'bg-red-600 text-white');   // green done, red missing
  const save = (f: object) => api(`/eras/${code}/nodes/${s.id}`, { method: 'PATCH', body: JSON.stringify(f) })
    .then(() => { setErr(''); load(); }).catch((e) => setErr(e.message));   // one field, then read back
  return (
    <div className="space-y-3 p-4">
      <Breadcrumbs items={[{ label: t('eras'), href: '/eras' }, { label: `${loc(d.name, locale)}（${d.year}）`, href: `/eras/${code}` },
                           { label: loc(s.name, locale) }]} />
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <section className="grid max-w-5xl gap-3 rounded border bg-white p-3 md:grid-cols-2">
        <TextField label={t('name')} value={s.name} onSave={(v) => save({ name: v })} />
        <div className="text-sm text-slate-600">{t('date')}：{s.date?.calendar} {s.date?.from} – {s.date?.to}</div>   {/* shown only */}
        <TextField label={t('summary')} value={s.summary} onSave={(v) => save({ summary: v })} area />
        <TextField label={t('letter')} value={s.letter} onSave={(v) => save({ letter: v })} area />
      </section>
      <table className="w-fit bg-white text-sm">
        <thead><tr className="border-b text-left"><th className="p-2">#</th><th className="p-2">{t('event')}</th><th className="p-2">{t('date')}</th>
          <th className="p-2">{t('content')}</th><th className="p-2">{t('evStatus')}</th></tr></thead>
        <tbody>{s.events.map((e, n) => (
          <tr key={e.id} className="border-b align-top">
            <td className="p-2 text-slate-500">{n + 1}</td>
            <td className="p-2"><Link href={`/${locale}/eras/${code}/${s.id}/${e.id}`} className="text-blue-700 hover:underline">{loc(e.title, locale)}</Link></td>
            <td className="p-2">{e.date?.from}{e.date?.to && e.date.to !== e.date.from ? ` – ${e.date.to}` : ''}</td>
            <td className="p-2"><table className="text-xs"><thead><tr><th />{COLS.map((c) => <th key={c} className="px-1 font-normal text-slate-500">{t(`col.${c}`)}</th>)}</tr></thead>
              <tbody>{e.pages.map((p, i) => (                         /* owner 12-01: 3 scenes x 4 contents */
                <tr key={i}><td className="pr-1 text-slate-500">{i + 1}</td>
                  {COLS.map((c) => { const v = cell(e, p, i, c, rifts); return <td key={c} className={`border border-white px-2 text-center ${bg(v)}`}>{v === null ? '—' : v ? '✓' : '✗'}</td>; })}
                </tr>))}
              </tbody></table></td>
            <td className={`p-2 ${evst(e) === 'review' ? 'font-semibold text-amber-700' : ''}`}>{t(`evSt.${evst(e)}`)}</td>
          </tr>))}
        </tbody>
      </table>
    </div>
  );
}
