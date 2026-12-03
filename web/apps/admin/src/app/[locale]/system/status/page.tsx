'use client';
// GPU status (owner 12-01): hosts, every card (memory, load, models, running jobs), the queue in dispatch order and
// counts from gpu_mgmt, plus this project's own queues. GET /admin/gpu-status every 30 s, only while this page is
// open and the browser tab is visible; shows when it was last updated.
import { useCallback, useEffect, useState } from 'react';            // data, timer
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › GPU 狀態

type Job = { id: string; client: string; kind: string; status: string; started_at: number | null; running_s: number | null; progress: number | null };
type Card = { gpu: string; active: boolean; healthy: boolean; takes: string[]; total_mb: number | null; used_mb: number | null; util_pct: number | null;
  models: string[]; jobs: Job[]; fail_streak: number | null; last_error: string | null; reported_at: number | null };
type Q = { id: string; client: string; kind: string; submitted_at: number; waiting_s: number; position: number; gpu_pinned: string | null; eta_s: number | null };
type Status = { at: number; gpu_error: string | null; myrealm: { render: { queued: number; running: number; failed: number }; scene_queued: number };
  gpu: null | { dispatcher: string | null; hosts: { machine: string; cards: number; last_report_at: number | null; healthy: boolean }[];
    gpus: Card[]; queue: Q[]; queue_total: number; counts: Record<string, number> } };

const EVERY = 30000;                                                 // owner 12-01: every 30 s
const ago = (s: number | null) => (s === null ? '—' : s < 60 ? `${s}s` : s < 3600 ? `${Math.floor(s / 60)}m${s % 60}s` : `${Math.floor(s / 3600)}h${Math.floor((s % 3600) / 60)}m`);
const time = (ms: number | null) => (ms ? new Date(ms).toLocaleTimeString() : '—');

export default function GpuPage() {
  const t = useTranslations('gpu');                                  // labels
  const m = useTranslations('menu');                                 // page name
  const [d, setD] = useState<Status | null>(null);                   // last answer
  const [err, setErr] = useState('');                                // API error
  const load = useCallback(() => api<Status>('/gpu-status').then((x) => { setD(x); setErr(''); }).catch((e) => setErr(e.message)), []);
  useEffect(() => {                                                  // only while this page is open and visible
    load();
    const id = setInterval(() => { if (document.visibilityState === 'visible') load(); }, EVERY);
    const back = () => { if (document.visibilityState === 'visible') load(); };   // coming back to the tab: refresh at once
    document.addEventListener('visibilitychange', back);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', back); };
  }, [load]);
  const g = d?.gpu;
  return (
    <div className="space-y-4">
      <Breadcrumbs items={[{ label: m('system') }, { label: m('status') }]} />   {/* 後台 › 系統 › 狀態 (owner 12-01) */}
      <div className="flex items-center gap-3 text-sm text-slate-600">
        <span>{t('updated')}：{d ? new Date(d.at).toLocaleString() : '…'}</span>   {/* last update timestamp */}
        <span>{t('every')}</span>
        <button onClick={load} className="rounded border px-2 py-0.5">{t('refresh')}</button>
      </div>
      {(err || d?.gpu_error) && <div className="rounded bg-red-50 p-2 text-red-700">{err || d?.gpu_error}</div>}
      {g && <>
        <section className="flex flex-wrap gap-3 text-sm">             {/* hosts + counts */}
          {g.hosts.map((h) => (
            <div key={h.machine} className={`rounded border bg-white px-3 py-2 ${h.healthy ? '' : 'border-red-400'}`}>
              <div className="font-semibold">{h.machine} {h.machine === g.dispatcher && <span className="text-xs text-slate-500">（{t('dispatcher')}）</span>}</div>
              <div className="text-xs text-slate-600">{t('cards', { n: h.cards })}・{h.healthy ? t('ok') : t('down')}・{time(h.last_report_at)}</div>
            </div>))}
          <div className="rounded border bg-white px-3 py-2 text-xs text-slate-600">
            {Object.entries(g.counts).map(([k, v]) => <div key={k}>{t(`count.${k}`)}：<b>{v}</b></div>)}
          </div>
          <div className="rounded border bg-white px-3 py-2 text-xs text-slate-600">
            <div className="font-semibold text-slate-800">myrealm</div>
            <div>{t('ourRender')}：{t('qr', { q: d!.myrealm.render.queued, r: d!.myrealm.render.running })}・{t('failed')} {d!.myrealm.render.failed}</div>
            <div>{t('ourScene')}：{t('q', { q: d!.myrealm.scene_queued })}</div>
          </div>
        </section>
        <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">  {/* one card per GPU */}
          {g.gpus.map((c) => (
            <div key={c.gpu} className={`space-y-1 rounded border bg-white p-3 text-xs ${!c.active ? 'opacity-50' : c.healthy ? '' : 'border-red-400'}`}>
              <div className="flex items-center justify-between text-sm">
                <span className="font-semibold">{c.gpu}</span>
                <span className={`rounded px-1 text-white ${c.healthy ? 'bg-green-600' : 'bg-red-600'}`}>{c.healthy ? t('ok') : t('down')}</span>
              </div>
              <div>{t('mem')}：{c.used_mb ?? '—'}／{c.total_mb ?? '—'} MB・{t('util')} {c.util_pct ?? '—'}%</div>
              <div className="h-1.5 overflow-hidden rounded bg-slate-200"><div className="h-full bg-sky-600" style={{ width: `${c.total_mb ? ((c.used_mb ?? 0) / c.total_mb) * 100 : 0}%` }} /></div>
              {!!c.models.length && <div className="truncate text-slate-500" title={c.models.join(', ')}>{t('models')}：{c.models.join(', ')}</div>}
              <div className="text-slate-500">{t('takes')}：{c.takes.join(', ') || '—'}</div>
              {c.jobs.length ? c.jobs.map((j) => (
                <div key={j.id} className="rounded bg-amber-50 p-1">▶ <b>{j.kind}</b>・{j.client}・{j.status}・{ago(j.running_s)}<span className="ml-1 font-mono text-slate-400">{j.id.slice(0, 8)}</span></div>))
                : <div className="text-slate-400">{t('idle')}</div>}
              {c.last_error && <div className="text-red-600">{c.last_error}{c.fail_streak ? `（×${c.fail_streak}）` : ''}</div>}
              <div className="text-slate-400">{t('reported')}：{time(c.reported_at)}</div>
            </div>))}
        </section>
        <section className="space-y-1">                                {/* the queue in dispatch order */}
          <h2 className="font-semibold">{t('queue', { n: g.queue_total })}</h2>
          {g.queue.length ? <table className="w-fit bg-white text-xs">
            <thead><tr className="border-b text-left text-slate-600">{['pos', 'kind', 'client', 'pinned', 'submitted', 'waiting', 'id'].map((h) => <th key={h} className="p-1.5 font-medium">{t(`h.${h}`)}</th>)}</tr></thead>
            <tbody>{g.queue.map((q) => (
              <tr key={q.id} className="border-b"><td className="p-1.5">{q.position}</td><td className="p-1.5">{q.kind}</td><td className="p-1.5">{q.client}</td>
                <td className="p-1.5">{q.gpu_pinned ?? '—'}</td><td className="p-1.5">{time(q.submitted_at)}</td><td className="p-1.5">{ago(q.waiting_s)}</td>
                <td className="p-1.5 font-mono text-slate-400">{q.id.slice(0, 8)}</td></tr>))}
            </tbody></table> : <div className="text-sm text-slate-500">{t('empty')}</div>}
        </section>
      </>}
    </div>
  );
}
