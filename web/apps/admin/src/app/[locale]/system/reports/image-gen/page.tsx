'use client';
// Image generation reports (owner 12-04, 系統 › 報表 › 產圖): script/image_round.py writes one a round (cron, 10 min).
// Pick an era and a report (newest by default): progress per role (done / needed, first batch / 45° / total), the
// counts since the last round and over 60 min / 12 h / 24 h, then this round's reviews, sends and queue.
import { useEffect, useState } from 'react';                         // data
import { useLocale, useTranslations } from 'next-intl';              // labels, era name language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 系統 › 報表 › 產圖
import { useSortKey, sortOrder, sortTh } from '@/lib/useSort';      // owner 12-04: sortable tables

type ND = { need: number; done: number };                            // needed / done (approved)
type Prog = { people?: number; first: ND; sides: ND; total: ND };    // one role's progress
type Counts = { generated: number; reviewed: number; approved: number; rejected: number };
type Review = { id: string; variant: string; result: string; note: string; at: number; report?: string };   // at: when it was reviewed
type Summary = { slots: number; approved: number; pending: number; rejected: number; none: number; to_draw: number; per_hour: number;
  reject_rate: number; eta_hours: number | null; queue: Record<string, number> };   // owner 12-05: summary of the whole era
type Report = { name: string; summary?: Summary; params?: Record<string, unknown>; era: string; era_name: Record<string, string> | null; at: number; prev_at: number | null; target: number;
  new_characters: Record<string, number>; progress: Record<string, Prog>;
  since_last: Counts; last_60m: Counts; last_12h: Counts; last_24h: Counts;
  this_round: { reviewed: Review[]; sent_images: number; skipped: Record<string, number>; errors: string[]; queue: Record<string, number> } };

const LANG: Record<string, string> = { 'zh-TW': 'zh_tw', 'zh-CN': 'zh_cn', en: 'en', ja: 'ja' };   // page locale -> era name key
const ROLES = ['figure_male', 'figure_maid', 'starter', 'rift', 'maid', 'all'];                    // owner 12-04 order, then the sum
const WINDOWS = ['since_last', 'last_60m', 'last_12h', 'last_24h'] as const;                       // owner 12-04 windows
const COUNTS = ['generated', 'reviewed', 'approved', 'rejected'] as const;                          // the four numbers
const pct = (x: ND) => (x.need ? `${Math.floor((x.done / x.need) * 100)}%` : '—');                  // done share
const when = (ms: number | null) => (ms ? new Date(ms).toLocaleString() : '—');                     // a timestamp
const PAGE = 50;                                                     // owner 12-04: 50 reviews a page

export default function ImageGenPage() {
  const t = useTranslations('imageGen');                             // labels
  const locale = useLocale();
  const [eras, setEras] = useState<string[]>([]);                    // eras with reports
  const [era, setEra] = useState('');                                // picked era
  const [names, setNames] = useState<string[]>([]);                  // its reports, newest first
  const [name, setName] = useState('latest');                        // picked report
  const [r, setR] = useState<Report | null>(null);                   // the report
  const [err, setErr] = useState('');
  const [tick, setTick] = useState(0);                               // refresh button
  const [revs, setRevs] = useState<Review[]>([]);                    // owner 12-04: every review in the kept reports (24 h)
  const [pg, setPg] = useState(0);                                   // the shown page (only this table changes)
  useEffect(() => { if (era) api<Review[]>(`/reports/image-gen/${era}/reviews`).then((x) => { setRevs(x); setPg(0); }).catch((e) => setErr(e.message)); }, [era, tick]);
  const [sk, setSk] = useSortKey();                                  // the clicked column
  const order = sortOrder(revs, (v, k) => k === 'at' ? v.at : k === 'variant' ? v.variant : k === 'result' ? v.result : k === 'report' ? v.report ?? '' : v.note, sk);
  const th = (k: string, label: string) => sortTh(sk, (v) => { setSk(v); setPg(0); }, k, label);   // a new order starts at page 1
  const pages = Math.max(1, Math.ceil(revs.length / PAGE));          // how many pages
  useEffect(() => { api<string[]>('/reports/image-gen').then((x) => { setEras(x); if (x.length) setEra((e) => e || x[0]); }).catch((e) => setErr(e.message)); }, [tick]);
  useEffect(() => { if (era) api<string[]>(`/reports/image-gen/${era}`).then(setNames).catch((e) => setErr(e.message)); }, [era, tick]);
  useEffect(() => { if (era) api<Report>(`/reports/image-gen/${era}/${name}`).then((x) => { setR(x); setErr(''); }).catch((e) => setErr(e.message)); }, [era, name, tick]);
  const cell = 'p-1.5 border-b';
  return (
    <div className="space-y-4">
      <Breadcrumbs />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <label>{t('era')}：<select value={era} onChange={(e) => { setEra(e.target.value); setName('latest'); }} className="rounded border px-1">
          {eras.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>
        <label>{t('report')}：<select value={name} onChange={(e) => setName(e.target.value)} className="rounded border px-1">
          <option value="latest">{names[0] ?? '—'}</option>
          {names.slice(1).map((x) => <option key={x} value={x}>{x}</option>)}</select></label>
        <button onClick={() => setTick((x) => x + 1)} className="rounded border px-2 py-0.5">{t('refresh')}</button>
      </div>
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      {!eras.length && !err && <div className="text-sm text-slate-500">{t('none')}</div>}
      {r && <>
        <div className="text-sm text-slate-700">                       {/* which era, when */}
          <b>{r.era}</b> {r.era_name?.[LANG[locale]] ?? ''}・{t('at')} {when(r.at)}・{t('prev')} {when(r.prev_at)}・{t('target')} {r.target}
        </div>
        {r.summary && <section className="space-y-1">                  {/* owner 12-05: summary of the whole era */}
          <h2 className="font-semibold">{t('summary')}</h2>
          <table className="w-fit bg-white text-xs"><tbody>{([
            ['sumSlots', r.summary.slots.toLocaleString()], ['approved', r.summary.approved.toLocaleString()], ['sumPending', r.summary.pending.toLocaleString()],
            ['sumRejected', r.summary.rejected.toLocaleString()], ['sumNone', r.summary.none.toLocaleString()], ['sumToDraw', r.summary.to_draw.toLocaleString()],
            ['sumQueue', ['queued', 'running', 'failed'].map((k) => r.summary!.queue[k] ?? 0).join('／')], ['sumPace', `${r.summary.per_hour}`],
            ['sumReject', `${Math.round(r.summary.reject_rate * 100)}%`],
            ['sumEta', r.summary.eta_hours == null ? '—' : t('etaVal', { h: r.summary.eta_hours, d: (r.summary.eta_hours / 24).toFixed(1) })],
          ] as const).map(([k, v]) => <tr key={k}><td className={`${cell} text-slate-600`}>{t(k)}</td><td className={`${cell} font-medium`}>{v}</td></tr>)}</tbody></table>
        </section>}
        {r.params && <section className="space-y-1">                   {/* owner 12-05: the settings this round ran with */}
          <h2 className="font-semibold">{t('params')}</h2>
          <table className="w-fit bg-white text-xs"><tbody>{Object.entries(r.params).map(([k, v]) => (
            <tr key={k}><td className={`${cell} font-mono text-slate-600`}>{k}</td><td className={`${cell} font-mono`}>{typeof v === 'object' ? JSON.stringify(v) : String(v)}</td></tr>))}</tbody></table>
        </section>}
        <section className="space-y-1">                                {/* progress per role (owner 12-04 table) */}
          <h2 className="font-semibold">{t('progress')}</h2>
          <table className="w-fit bg-white text-xs"><thead><tr className="text-left text-slate-600">
            {['role', 'people', 'first', 'sides', 'total'].map((h) => <th key={h} className={`${cell} font-medium`}>{t(h)}</th>)}</tr></thead>
            <tbody>{ROLES.filter((k) => r.progress[k]).map((k) => { const p = r.progress[k]; return (
              <tr key={k} className={k === 'all' ? 'font-semibold' : ''}><td className={cell}>{t(k)}</td><td className={cell}>{p.people ?? ''}</td>
                {(['first', 'sides', 'total'] as const).map((x) => <td key={x} className={cell}>{p[x].done.toLocaleString()}／{p[x].need.toLocaleString()}（{pct(p[x])}）</td>)}</tr>); })}
            </tbody></table>
        </section>
        <section className="space-y-1">                                {/* counts per window */}
          <h2 className="font-semibold">{t('counts')}</h2>
          <table className="w-fit bg-white text-xs"><thead><tr className="text-left text-slate-600">
            <th className={`${cell} font-medium`}>{t('window')}</th>{COUNTS.map((c) => <th key={c} className={`${cell} font-medium`}>{t(c)}</th>)}</tr></thead>
            <tbody>{WINDOWS.map((w) => <tr key={w}><td className={cell}>{t(w)}</td>{COUNTS.map((c) => <td key={c} className={cell}>{r[w][c]}</td>)}</tr>)}</tbody></table>
        </section>
        <section className="space-y-1 text-xs">                        {/* this round */}
          <h2 className="text-base font-semibold">{t('round')}</h2>
          <div>{t('newChars')}：{Object.entries(r.new_characters).map(([k, v]) => `${t(k)} ${v}`).join('、')}</div>
          <div>{t('sent')}：{r.this_round.sent_images}・{t('queue')}：{['queued', 'running', 'failed'].map((s) => r.this_round.queue[s] ?? 0).join('／')}</div>
          <div>{t('skipped')}：{Object.entries(r.this_round.skipped).map(([k, v]) => `${k} ${v}`).join('、') || '—'}</div>
          {!!r.this_round.errors.length && <div className="text-red-600">{t('errors')}：{r.this_round.errors.join('、')}</div>}
          <div className="space-y-1">                                  {/* owner 12-04: every review of the last 24 h, 50 a page, sortable */}
            <div className="flex items-center gap-2">
              <span>{t('reviews', { n: revs.length })}</span>
              <button disabled={pg === 0} onClick={() => setPg(pg - 1)} className="rounded border px-2 disabled:opacity-40">‹</button>
              <span>{pg + 1}／{pages}</span>
              <button disabled={pg >= pages - 1} onClick={() => setPg(pg + 1)} className="rounded border px-2 disabled:opacity-40">›</button>
            </div>
            <table className="w-fit bg-white"><thead><tr className="border-b text-left text-slate-600">
              <th className="p-2">#</th>{th('at', t('time'))}{th('variant', 'slot')}{th('result', t('result'))}{th('note', t('note'))}{th('report', t('report'))}</tr></thead>
              <tbody>{order.slice(pg * PAGE, pg * PAGE + PAGE).map((i, n) => { const v = revs[i]; return (
                <tr key={`${v.id}-${v.at}`}><td className={`${cell} text-slate-500`}>{pg * PAGE + n + 1}</td>
                  <td className={`${cell} whitespace-nowrap`}>{when(v.at)}</td><td className={`${cell} font-mono`}>{v.variant}</td>
                  <td className={`${cell} ${v.result === 'approved' ? 'text-green-700' : 'text-red-700'}`}>{v.result === 'error' ? t('errors') : t(v.result)}</td>
                  <td className={cell}>{v.note}</td><td className={`${cell} text-slate-500`}>{v.report}</td></tr>); })}</tbody></table>
          </div>
        </section>
      </>}
    </div>
  );
}
