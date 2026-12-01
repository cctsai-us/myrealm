'use client';
// One Event: edit title / altered / mission fee; its 3 pages side by side (9:16 picture + review, narrative 4 languages); regen the event.
import { useEffect, useState } from 'react';                         // data state
import { useParams } from 'next/navigation';                         // [code], [siteId], [eventId]
import { useLocale, useTranslations } from 'next-intl';              // locale + labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代 › <era> › <site> › <event>
import TextField, { type T4 } from '@/components/TextField';         // 4-language field
import PageReview, { type Pg } from '@/components/PageReview';       // picture + approve / reject

type Page = Pg & { narrative: T4; figure_ids?: string[] };           // one Event page
type Ev = { id: string; title: T4; altered: T4; letter?: T4; status?: string; date?: { from?: string; to?: string }; prefer?: string; mission_fee?: number; pages: Page[] };
const ATTRS = ['intelligence', 'endurance', 'strength'] as const;    // owner 12-01: one of these per Event (maid stats)
type Era = { name: Name; year: number; sites: { id: string; name: Name; events: Ev[] }[]; universe?: { figure?: { id: string; name: Name }[] } };

export default function EventPage() {
  const { code, siteId, eventId } = useParams<{ code: string; siteId: string; eventId: string }>();   // URL ids
  const t = useTranslations('eraDetail');                            // labels
  const locale = useLocale();                                        // for names
  const [d, setD] = useState<Era | null>(null);                      // the era.json
  const [err, setErr] = useState('');                                // API error
  const [msg, setMsg] = useState('');                                // last action result
  const load = () => api<Era>(`/eras/${code}/data`).then(setD).catch((e) => setErr(e.message));   // (re)read
  useEffect(() => { load(); }, [code]);                              // once per era
  const s = d?.sites.find((x) => x.id === siteId);                   // this site
  const e = s?.events.find((x) => x.id === eventId);                 // this Event
  if (!d || !s || !e) return <div className="p-4">{err || '…'}</div>;   // loading / error / unknown id
  const save = (id: string, f: object) => api(`/eras/${code}/nodes/${id}`, { method: 'PATCH', body: JSON.stringify(f) })
    .then(() => { setErr(''); load(); }).catch((x) => setErr(x.message));   // one node's fields, then read back
  const regen = () => confirm(t('regenConfirm')) && api(`/eras/${code}/events/${e.id}/regen`, { method: 'POST' })
    .then(() => { setMsg(t('regenSent')); load(); }).catch((x) => setErr(x.message));   // queue it; 3 pages -> pending
  const ready = !!(e.letter?.zh_tw as string) && e.pages.length > 0 && e.pages.every((p) => p.status === 'approved' && p.scene?.asset_id);   // owner 11-30: letter + every scene approved
  const st = e.status ?? 'draft';                                    // draft / published / unpublished
  const publish = (on: boolean) => api(`/eras/${code}/events/${e.id}/publish`, { method: 'PUT', body: JSON.stringify({ published: on }) })
    .then(() => { setErr(''); load(); }).catch((x) => setErr(x.message));   // then read back
  const btn = (off: boolean, on: string) => `rounded px-3 py-1 text-sm ${off ? 'cursor-not-allowed bg-slate-300 text-slate-500' : `${on} text-white`}`;   // greyed when not usable
  const fig = (id: string) => loc(d.universe?.figure?.find((f) => f.id === id)?.name, locale) || id;   // figure name
  return (
    <div className="space-y-3 p-4">
      <Breadcrumbs items={[{ label: t('eras'), href: '/eras' }, { label: `${loc(d.name, locale)}（${d.year}）`, href: `/eras/${code}` },
                           { label: loc(s.name, locale), href: `/eras/${code}/${s.id}` }, { label: loc(e.title, locale) }]} />
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      {msg && <div className="rounded bg-slate-100 p-2 text-sm">{msg}</div>}
      <div className="flex items-center gap-2">                    {/* owner 11-30: Event status + publish / unpublish */}
        <span className={`rounded px-2 py-0.5 text-xs text-white ${st === 'published' ? 'bg-green-700' : st === 'unpublished' ? 'bg-red-700' : 'bg-slate-500'}`}>{t(`evSt.${st}`)}</span>
        <button onClick={() => publish(true)} disabled={st === 'published' || !ready} className={btn(st === 'published' || !ready, 'bg-green-700')}>{t('publish')}</button>
        <button onClick={() => publish(false)} disabled={st !== 'published'} className={btn(st !== 'published', 'bg-red-700')}>{t('unpublish')}</button>
        <label className="ml-4 text-sm">{t('prefer')}                  {/* owner 12-01: the stat this Event favors */}
          <select value={e.prefer ?? ''} onChange={(x) => save(e.id, { prefer: x.target.value })} className="ml-2 rounded border px-2 py-1">
            {!e.prefer && <option value="">—</option>}
            {ATTRS.map((a) => <option key={a} value={a}>{t(`attr.${a}`)}</option>)}
          </select>
        </label>
        <span className="ml-4 text-sm text-slate-600">{t('date')}：{e.date?.from}{e.date?.to && e.date.to !== e.date.from ? ` – ${e.date.to}` : ''}</span>
      </div>
      <section className="grid max-w-5xl gap-3 rounded border bg-white p-3 md:grid-cols-2">
        <TextField label={t('title')} value={e.title} onSave={(v) => save(e.id, { title: v })} />
        <TextField label={t('altered')} value={e.altered} onSave={(v) => save(e.id, { altered: v })} area />
        <label className="text-sm">{t('missionFee')}
          <input type="number" min={0} defaultValue={e.mission_fee ?? ''} className="ml-2 w-32 rounded border px-2 py-1"
                 onBlur={(x) => Number(x.target.value) !== e.mission_fee && save(e.id, { mission_fee: x.target.value === '' ? null : Number(x.target.value) })} />
        </label>
      </section>
      <button onClick={regen} className="rounded bg-slate-800 px-3 py-1 text-white">{t('regen')}</button>   {/* the 3 pages again */}
      <div className="grid w-fit gap-3 lg:grid-cols-[repeat(3,24rem)]">{e.pages.map((p, i) => (
        <section key={p.id} className="space-y-2 rounded border bg-white p-3">
          <div className="font-semibold">{i + 1}. {t(`kind.${p.kind}`)}</div>                       {/* time_place / history / rift */}
          <PageReview code={code} page={p} onDone={load} />                                         {/* picture + review */}
          {!!p.figure_ids?.length && <div className="text-xs text-slate-600">{t('figures')}：{p.figure_ids.map(fig).join('、')}</div>}
          <TextField label={t('narrative')} value={p.narrative} onSave={(v) => save(p.id, { narrative: v })} area />   {/* -> pending */}
        </section>))}
      </div>
    </div>
  );
}
