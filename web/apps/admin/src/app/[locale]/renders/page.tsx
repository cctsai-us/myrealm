'use client';
// 最近產圖 (owner 12-01): every generated picture, newest first, with where it belongs (era › site › Event › page for
// scenes; era › character for era characters) and the jobs not finished (character queue of every era, scene queue).
// Filters: era (?era=), type, status. Only small thumbnails (thumb API); the file is downloaded only in the large view
// (owner 12-01, slow lines), which also has approve / reject. GET /admin/renders/recent every 30 s while this page is visible.
import { Suspense, useCallback, useEffect, useState } from 'react';  // data, timer; Suspense for the production build
import { useSearchParams } from 'next/navigation';                   // ?era= from the characters page
import { useLocale, useTranslations } from 'next-intl';              // labels, names
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 最近產圖
import HeadThumb from '@/components/HeadThumb';                     // small picture from the thumb API
import { PicModal, type Pic } from '@/components/CharPics';         // large view + approve / reject
import ImageChecks from '@/components/ImageChecks';                  // owner 12-03: 建議移除 tab

type Ev = { event_id: string; event: Name; site: Name; site_id: string };
type At = { era?: string; era_name?: Name; site?: Name; event?: Name; event_id?: string; site_id?: string; page?: number; page_kind?: string;
  name?: Name; kind?: string; events?: Ev[] };
type RPic = Pic & { group: string; kind: string; figure_id?: string | null; at: At;
  path?: string; model?: string; style?: string | null; outfit?: string | null; sizes?: number[]; note?: string | null;   // owner 12-02: more info
  maid?: { id: string; name: Name; kind: string; status: string } | null };
type Job = { job: string; state: string; ahead?: number; error?: string; group: string; era?: string; era_name?: Name; name?: Name; kind?: string;
  variant_outfit?: string; set?: string; yaws?: number[]; site?: Name; event?: Name; pages?: number; queued_at?: number | null };
type Recent = { at: number; eras: { code: string; name: Name }[]; jobs: Job[]; pictures: RPic[] };

const EVERY = 30000;                                                 // owner 12-01: every 30 s
const TW = new Intl.DateTimeFormat('zh-TW', { timeZone: 'Asia/Taipei', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
const when = (ms?: number | null) => {                               // owner 12-01: Taiwan time MM-DD HH:mm
  if (!ms) return '—';
  const p = Object.fromEntries(TW.formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return `${p.month}-${p.day} ${p.hour}:${p.minute}`;
};

function RendersInner() {
  const t = useTranslations('recent');                               // labels
  const c = useTranslations('chars');                                // shared labels (status, approve …)
  const m = useTranslations('menu');
  const locale = useLocale();
  const [era, setEra] = useState(useSearchParams().get('era') ?? '');   // filters
  const [group, setGroup] = useState('');
  const [status, setStatus] = useState('pending');                   // owner 12-03: open on 待審 only
  const [kind, setKind] = useState('');                              // owner 12-03: one character kind (labels under the era)
  const [d, setD] = useState<Recent | null>(null);
  const [err, setErr] = useState('');
  const [big, setBig] = useState<RPic | null>(null);
  const [show, setShow] = useState('all');                           // job filter
  const load = useCallback(() => {
    const q = new URLSearchParams({ limit: '200', ...(era && { era }), ...(group && { group }), ...(status && { status }), ...(kind && { kind }) });
    return api<Recent>(`/renders/recent?${q}`).then((x) => { setD(x); setErr(''); }).catch((e) => setErr(e.message));
  }, [era, group, status, kind]);
  useEffect(() => {                                                  // only while this page is open and visible
    load();
    const id = setInterval(() => { if (document.visibilityState === 'visible') load(); }, EVERY);
    const back = () => { if (document.visibilityState === 'visible') load(); };
    document.addEventListener('visibilitychange', back);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', back); };
  }, [load]);
  const [why, setWhy] = useState<Record<string, string>>({});       // a picture's last action result (e.g. why it was not redrawn)
  const who = (p: RPic) => `${L(p.at.name) || L(p.at.event) || p.kind} ${p.variant ?? ''}`;   // for the confirm boxes
  const unlock = (p: RPic, note: string) => p.status === 'approved'   // an approved picture is locked: reject it first (approved -> rejected is allowed)
    ? api(`/assets/${p.id}/reject`, { method: 'POST', body: JSON.stringify({ note }) }) : Promise.resolve(null);
  const del = (p: RPic) => confirm(t('delConfirm', { what: who(p) }) + (p.status === 'approved' ? `\n${t('approvedNote')}` : '')) &&   // DB, ai-02 file and S3
    unlock(p, t('autoNoteDelete')).then(() => api(`/assets/${p.id}`, { method: 'DELETE' })).then(load).catch((e) => setErr(e.message));
  const redraw = (p: RPic) => confirm(t('redrawConfirm', { what: who(p) }) + (p.status === 'approved' ? `\n${t('approvedNote')}` : '')) &&   // owner 12-01: redraw = delete + draw again
    unlock(p, t('autoNoteRedraw')).then(() => api<{ queued: string[]; skipped: { code: string; message: string }[]; deleted: number }>(`/eras/${p.at.era}/characters/assets/${p.id}/redraw`, { method: 'POST' }))
      .then((r) => { setWhy({ ...why, [p.id]: r.skipped?.length ? r.skipped.map((x) => x.message).join('；') : t('redrawn') }); load(); })
      .catch((e) => setErr(e.message));
  const rejectOne = (p: RPic) => { const note = prompt(c('rejectWhy')) ?? ''; if (!note.trim()) return;   // a reason is needed
    api(`/assets/${p.id}/reject`, { method: 'POST', body: JSON.stringify({ note }) }).then(load).catch((e) => setErr(e.message)); };
  const review = (p: Pic, ok: boolean) => {                          // approve / reject from the large view
    const note = ok ? '' : prompt(c('rejectWhy')) ?? '';
    if (!ok && !note.trim()) return;
    api(`/assets/${p.id}/${ok ? 'approve' : 'reject'}`, { method: 'POST', body: JSON.stringify({ note }) })
      .then(() => { setBig(null); load(); }).catch((e) => setErr(e.message));
  };
  const L = (n?: Name | null) => (n ? loc(n, locale) : '');
  const charLink = (p: RPic) => {                                    // owner 12-01: the right tab, maid kind and picture set, row opened
    const k = /^s(\d+)_/.exec(p.variant ?? '')?.[1];                 // s{k}_… -> set k (regular maids, rifts, non-event maids)
    const tab = { figure: 'figure', fig_maid: 'maid', maid: 'maid', rift: 'rift', starter: 'starter' }[p.at.kind ?? ''] ?? 'figure';
    const q = new URLSearchParams({ tab, ...(p.at.kind === 'maid' && { kind: 'reg' }), ...(k && { set: k }), ...(p.figure_id && { open: p.figure_id }) });
    return `/${locale}/eras/${p.at.era}/characters?${q}`;
  };
  const place = (p: RPic) => {                                       // where the picture belongs, with links
    const a = p.at;
    if (!a.era) return p.maid                                        // owner 12-02: maid pictures get a clickable path too
      ? <span><a href={`/${locale}/assets`} className="text-blue-700 hover:underline">{m('assets')}</a> ›{' '}
          <a href={`/${locale}/maids/${p.maid.id}`} className="text-blue-700 hover:underline">{L(p.maid.name) || p.maid.id.slice(0, 8)}</a>
          <span className="text-slate-500">（{p.maid.kind}）・{p.kind}</span></span>
      : <span className="text-slate-400">{t(`group.${p.group}`)}・{p.kind}</span>;   // no maid: as before
    const ev = (e: { site_id?: string; event_id?: string; event?: Name }) => (
      <a key={e.event_id} href={`/${locale}/eras/${a.era}/${e.site_id}/${e.event_id}`} className="text-blue-700 hover:underline">{L(e.event)}</a>);
    return p.group === 'scene'
      ? <span>{L(a.era_name)} › {L(a.site)} › {ev(a)} › {t('page', { n: a.page ?? 0 })}</span>
      : <span>{L(a.era_name)} › <a href={charLink(p)} className="text-blue-700 hover:underline">{L(a.name)}</a>（{t(`kind.${a.kind}`)}）
          {!!a.events?.length && <span className="block text-slate-500">{a.events.slice(0, 3).map((e, i) => <span key={e.event_id}>{i ? '、' : ''}{ev(e)}</span>)}{a.events.length > 3 ? ` …+${a.events.length - 3}` : ''}</span>}</span>;
  };
  const badge = (s: string) => (s === 'approved' ? 'bg-green-700' : s === 'rejected' ? 'bg-orange-500' : 'bg-slate-500');
  const stCls = (s: string) => (s === 'running' ? 'bg-sky-600' : s === 'failed' ? 'bg-red-600' : 'bg-slate-500');
  const jobs = (d?.jobs ?? []).filter((j) => show === 'all' || j.state === show);
  const n = (s: string) => d?.jobs.filter((j) => j.state === s).length ?? 0;
  const clearFailed = () => confirm(t('clearFailedConfirm', { n: n('failed') })) &&           // only the failed ids on screen
    api('/renders/failed/clear', { method: 'POST', body: JSON.stringify({ jobs: d!.jobs.filter((j) => j.state === 'failed').map((j) => j.job) }) }).then(load).catch((e) => setErr(e.message));
  const sel = 'rounded border px-2 py-1';
  return (
    <div className="space-y-4">
      <Breadcrumbs />
      <div className="flex flex-wrap items-center gap-2 text-sm">       {/* filters + last update */}
        <select value={era} onChange={(x) => { setEra(x.target.value); setKind(''); }} className={sel}>
          <option value="">{t('allEras')}</option>{(d?.eras ?? []).map((e) => <option key={e.code} value={e.code}>{L(e.name)}</option>)}</select>
        {era && <div className="flex gap-1">{['', 'figure', 'fig_maid', 'starter', 'rift', 'maid'].map((k) => (   // owner 12-03: labels under the era
          <button key={k} onClick={() => setKind(k)} className={`rounded px-2 py-0.5 ${kind === k ? 'bg-slate-700 text-white' : 'border'}`}>
            {k ? t(`kind.${k}`) : t('allKinds')}</button>))}</div>}
        <select value={group} onChange={(x) => setGroup(x.target.value)} className={sel}>
          <option value="">{t('allGroups')}</option>{['character', 'scene', 'other'].map((g) => <option key={g} value={g}>{t(`group.${g}`)}</option>)}</select>
        <select value={status} onChange={(x) => setStatus(x.target.value)} className={sel}>
          <option value="">{t('allStatus')}</option>{['pending', 'approved', 'rejected'].map((s) => <option key={s} value={s}>{c(`st.${s}`)}</option>)}</select>
        <span className="text-slate-600">{t('updated')}：{d ? new Date(d.at).toLocaleString() : '…'}</span>
        <button onClick={load} className="rounded border px-2 py-0.5">{t('refresh')}</button>
      </div>
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <section className="space-y-2">                                {/* the newest pictures */}
        <h2 className="font-semibold">{t('pictures', { n: d?.pictures.length ?? 0 })}</h2>
        <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">{(d?.pictures ?? []).map((p) => (
          <div key={p.id} className="flex gap-2 rounded border bg-white p-1.5 text-xs">
            <HeadThumb id={p.id} size={80} title={p.variant ?? ''} crop={p.group === 'scene' ? 'center' : p.group === 'character' ? 'head' : 'fit'}
                       onClick={() => setBig(p)} />
            <div className="min-w-0 space-y-0.5">
              <div>{place(p)}</div>
              <div className="font-mono text-[10px] text-slate-500">{p.variant ?? '—'}</div>
              {p.path && <div className="select-all break-all font-mono text-[10px] text-slate-600">{p.path}</div>}
              <div className="text-[10px] text-slate-500">{p.width}×{p.height}
                {!!p.sizes?.length && <>・{t('sizes')} {p.sizes.join('/')}</>}
                {p.model && <>・{t('model')} <span className="break-all">{p.model}</span></>}
                {p.outfit && <>・{t('outfit')} {p.outfit}</>}</div>
              {p.note && <div className="text-[10px] text-orange-700">{p.note}</div>}
              <div><span className={`rounded px-1 text-white ${badge(p.status)}`}>{c(`st.${p.status}`)}</span>
                <span className="ml-1 text-slate-400">{when(p.created_at)}</span></div>
              <div className="flex gap-1 pt-0.5">                           {/* owner 12-01: approved ones too (rejected first, then deleted / redrawn) */}
                {p.status !== 'rejected' && <button onClick={() => rejectOne(p)} className="rounded bg-orange-500 px-1.5 text-white">{c('reject')}</button>}
                {p.group === 'character' && p.at.era && <button onClick={() => redraw(p)} className="rounded bg-sky-700 px-1.5 text-white">{t('redraw')}</button>}
                <button onClick={() => del(p)} className="rounded bg-red-700 px-1.5 text-white">{c('delete')}</button>
              </div>
              {why[p.id] && <div className="text-amber-700">{why[p.id]}</div>}
            </div>
          </div>))}
        </div>
      </section>
      <section className="space-y-2">                                {/* jobs not finished */}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <h2 className="font-semibold">{t('jobs')}</h2>
          {['all', 'queued', 'running', 'failed'].map((s) => (
            <button key={s} onClick={() => setShow(s)} className={`rounded px-2 py-0.5 ${show === s ? 'bg-slate-700 text-white' : 'border'}`}>
              {t(`state.${s}`)} {s === 'all' ? d?.jobs.length ?? 0 : n(s)}</button>))}
          {show === 'failed' && n('failed') > 0 && <button onClick={clearFailed} className="rounded bg-red-700 px-2 py-0.5 text-white">{t('clearFailed', { n: n('failed') })}</button>}
        </div>
        <table className="w-fit bg-white text-xs">
          <thead><tr className="border-b text-left text-slate-600">{['state', 'time', 'era', 'name', 'kind', 'outfit', 'pose', 'yaws', 'info'].map((h) => <th key={h} className="p-1.5 font-medium">{t(`h.${h}`)}</th>)}</tr></thead>
          <tbody>{jobs.map((j, i) => (
            <tr key={`${i}.${j.job}`} className="border-b">
              <td className="p-1.5"><span className={`rounded px-1 text-white ${stCls(j.state)}`}>{t(`state.${j.state}`)}</span></td>
              <td className="whitespace-nowrap p-1.5">{when(j.queued_at)}</td>
              <td className="p-1.5">{L(j.era_name) || j.era || '—'}</td>
              <td className="p-1.5">{j.group === 'scene' ? `${L(j.site)} › ${L(j.event)}（${t('pagesN', { n: j.pages ?? 0 })}）` : L(j.name) || <span className="font-mono text-slate-400">{j.job.slice(0, 8)}</span>}</td>
              <td className="p-1.5">{j.group === 'scene' ? t('group.scene') : j.kind ? t(`kind.${j.kind}`) : '—'}</td>
              <td className="p-1.5 font-mono">{j.variant_outfit ?? '—'}</td>
              <td className="p-1.5">{j.set ?? '—'}</td>
              <td className="p-1.5">{j.yaws?.join(', ') ?? '—'}</td>
              <td className="p-1.5">{j.state === 'queued' ? t('ahead', { n: j.ahead ?? 0 }) : j.state === 'failed' ? <span className="text-red-600">{j.error}</span> : ''}</td>
            </tr>))}
          </tbody>
        </table>
      </section>
      {big && <PicModal pic={big} onClose={() => setBig(null)} onReview={review} />}
    </div>
  );
}

export default function RendersPage() {                             // Next build: useSearchParams needs a Suspense boundary to prerender
  const t = useTranslations('recent');                               // tab labels
  const [tab, setTab] = useState<'renders' | 'checks'>('renders');   // owner 12-03: 產圖 / 建議移除
  return (
    <div className="space-y-3">
      <div className="flex gap-2 text-sm">{(['renders', 'checks'] as const).map((k) => (
        <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1 ${tab === k ? 'bg-slate-700 text-white' : 'border'}`}>{t(`tab.${k}`)}</button>))}</div>
      {tab === 'renders' ? <Suspense fallback={null}><RendersInner /></Suspense> : <ImageChecks />}
    </div>);
}
