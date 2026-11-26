'use client';                                                        // admin page runs in the browser
// 女僕素材: one row per maid. Filters (all / approved / rejected, counted in maids), a "new outfit" block (text,
// uniform photo, OK), and per row: #, tick, headshot (click = Embla gallery with approve/reject on each picture),
// registry no, persona, default name, outfit count, status counts, latest time, action on the ticked maids.
import { useCallback, useEffect, useMemo, useState } from 'react';  // state, memo
import { useTranslations } from 'next-intl';                        // ui text
import { api } from '@/lib/api';                                     // same-origin admin API
import MaidGallery from '@/components/MaidGallery';                  // the pop-up carousel
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page

type Asset = { id: string; kind: string; status: string; style?: string | null; maid_id?: string | null;   // one picture
               created_at: number; reviewed_at?: number | null };   // times
type Maid = { id: string; archetype: string; registry_no: string; default_name?: string | null };   // pool row
type Row = { maid: string; pics: Asset[]; head: Asset; n: Record<string, number>; last: number };   // one maid's row
const FILTERS = ['all', 'approved', 'rejected'] as const;            // owner: ALL default, then approved, rejected
const STATES = ['approved', 'pending', 'rejected'] as const;         // order shown in the status column
type Filter = (typeof FILTERS)[number];                              // one of them

export default function AssetsPage() {                               // the page
  const t = useTranslations('assets');                               // asset texts
  const tm = useTranslations('maids');                               // column names shared with the pool page
  const [all, setAll] = useState<Asset[]>([]);                       // every maid picture
  const [maids, setMaids] = useState<Record<string, Maid>>({});      // pool by id
  const [filter, setFilter] = useState<Filter>('all');               // default = all
  const [ticked, setTicked] = useState<Set<string>>(new Set());      // ticked maid ids
  const [outfit, setOutfit] = useState('');                          // "new outfit" text
  const [photo, setPhoto] = useState<File | null>(null);             // "new uniform" photo
  const [sets, setSets] = useState(1);                               // "new maids": sets of 4
  const [gallery, setGallery] = useState<{ maid: string; start: number } | null>(null);   // open pop-up
  const [msg, setMsg] = useState('');                                // last result line
  const [error, setError] = useState('');                            // last API error

  const load = useCallback(() => {                                   // pictures + maids
    setError('');                                                    // fresh start
    api<Asset[]>('/assets?limit=1000').then((xs) => setAll(xs.filter((a) => a.maid_id))).catch((e) => setError(e.message));   // maid pictures only
    api<Maid[]>('/maids?limit=1000').then((ms) => setMaids(Object.fromEntries(ms.map((m) => [m.id, m])))).catch((e) => setError(e.message));
  }, []);
  useEffect(() => { load(); }, [load]);                              // first load

  const byMaid = useMemo<Row[]>(() => {                              // group pictures into one row per maid
    const g: Record<string, Asset[]> = {};                           // maid id -> pictures
    for (const a of all) (g[a.maid_id as string] ||= []).push(a);    // collect
    return Object.entries(g).map(([maid, ps]) => {                   // one row each
      const pics = [...ps].sort((x, y) => x.created_at - y.created_at);   // oldest first: the original comes first
      const n: Record<string, number> = {};                          // status -> count
      for (const p of pics) n[p.status] = (n[p.status] || 0) + 1;    // count
      const head = pics.find((p) => p.status === 'approved') || pics[0];   // earliest approved, else the first
      const last = Math.max(...pics.map((p) => p.reviewed_at || p.created_at));   // latest change
      return { maid, pics, head, n, last };                          // the row
    }).sort((x, y) => y.last - x.last);                              // newest activity first
  }, [all]);
  const rows = useMemo(() => (filter === 'all' ? byMaid : byMaid.filter((r) => r.n[filter])), [byMaid, filter]);   // shown
  const count = (f: Filter) => (f === 'all' ? byMaid.length : byMaid.filter((r) => r.n[f]).length);   // maids per tab
  const allTicked = rows.length > 0 && rows.every((r) => ticked.has(r.maid));   // header box state
  const tickAll = () => setTicked(allTicked ? new Set() : new Set(rows.map((r) => r.maid)));   // all shown on / off
  const tick = (id: string) => setTicked((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });   // one

  const send = async (ids: string[], action: 'approve' | 'reject') => {   // review pictures (asks a note to reject)
    if (!ids.length) return;                                         // nothing to do
    const note = action === 'reject' ? window.prompt(t('note'))?.trim() : '';   // a rejection needs a reason
    if (action === 'reject' && !note) return;                        // cancelled or empty: nothing sent
    setError('');                                                    // fresh
    for (const id of ids) {                                          // one call per picture
      await api(`/assets/${id}/${action}`, { method: 'POST', body: JSON.stringify({ note: note || null }) })
        .catch((e) => setError(e.message));                          // keep going, show the last error
    }
    load();                                                          // refresh (the gallery updates too)
  };
  const bulk = (action: 'approve' | 'reject') => {                   // action column: every matching picture of the ticked maids
    const target = action === 'approve' ? 'approved' : 'rejected';   // the status they will get
    const ids = byMaid.filter((r) => ticked.has(r.maid)).flatMap((r) => r.pics).filter((p) => p.status !== target).map((p) => p.id);
    send(ids, action).then(() => setTicked(new Set()));              // done with these
  };

  const generate = async () => {                                     // OK: new outfit for the ticked maids
    const maidIds = [...ticked];                                     // ticked rows are maids
    if (!maidIds.length) { setError(t('noneTicked')); return; }      // tick first
    if (!outfit.trim() && !photo) { setError(t('noOutfit')); return; }   // text or photo needed
    setError(''); setMsg('');                                        // fresh
    try {
      let ref_path: string | null = null;                            // uploaded photo path
      if (photo) {                                                   // upload it first
        const b64 = await new Promise<string>((ok, bad) => {         // file -> base64
          const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = bad; r.readAsDataURL(photo);
        });
        ref_path = (await api<{ ref_path: string }>('/uploads', { method: 'POST', body: JSON.stringify({ filename: photo.name, data_b64: b64 }) })).ref_path;
      }
      const r = await api<{ queued: string[]; skipped: string[] }>('/maids/render', {   // queue the jobs
        method: 'POST', body: JSON.stringify({ maid_ids: maidIds, outfit_text: outfit.trim(), ref_path }) });
      setMsg(t('queued', { n: r.queued.length, m: r.skipped.length }));   // e.g. 已排入 2 張，略過 0 位
      setTicked(new Set());                                          // done with these
    } catch (e) { setError((e as Error).message); }                  // show it
  };

  const genMaids = async () => {                                     // 產生新女僕: sets x 4 into the pool, a picture each
    setError(''); setMsg('');                                        // fresh
    try {
      const r = await api<{ maids: string[]; queued: string[] }>('/maids/new', { method: 'POST', body: JSON.stringify({ sets }) });
      setMsg(t('newMaidsQueued', { n: r.maids.length }));            // e.g. 已加入 4 位新女僕，正在產圖
      load();                                                        // they appear once their picture is registered
    } catch (e) { setError((e as Error).message); }                  // show it
  };

  const statusText = (r: Row) => STATES.filter((s) => r.n[s]).map((s) => `${t(`status.${s}`)} ${r.n[s]}`).join('、');   // 已核准 2、已退回 1
  const open = gallery ? byMaid.find((r) => r.maid === gallery.maid) : undefined;   // the maid in the pop-up

  return (
    <div>
      <Breadcrumbs items={[{ label: t('title') }]} />
      <h1 className="mb-3 text-lg font-bold">{t('title')}</h1>       {/* 女僕素材核准 */}
      <div className="mb-3 flex gap-2">                              {/* row 1: filters */}
        {FILTERS.map((f) => (
          <button key={f} onClick={() => { setFilter(f); setTicked(new Set()); }}   // switch, clear ticks
                  className={`rounded px-3 py-1 text-sm ${f === filter ? 'bg-slate-800 text-white' : 'border bg-white'}`}>
            {t(`filter.${f}`)} ({count(f)})                          {/* e.g. 已核准 (4) */}
          </button>))}
      </div>
      <div className={`mb-3 flex items-center gap-3 rounded border bg-white p-3 text-sm ${ticked.size ? 'opacity-40' : ''}`}>   {/* row 2: new maids; off while any maid is ticked */}
        <span>{t('genNew')}</span>                                   {/* 產生新女僕 */}
        <input type="number" min={1} max={25} value={sets} disabled={ticked.size > 0}
               onChange={(e) => setSets(Math.max(1, Math.min(25, Number(e.target.value) || 1)))} className="w-20 rounded border px-2 py-1" />
        <span>× 4</span>                                             {/* sets of four */}
        <button onClick={genMaids} disabled={ticked.size > 0} className="rounded bg-sky-700 px-4 py-1 text-white disabled:cursor-not-allowed">{t('generate')}</button>
      </div>
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded border bg-white p-3 text-sm">   {/* row 3: new outfit */}
        <label className="flex items-center gap-2">{t('newOutfit')}   {/* 新服裝 */}
          <input value={outfit} onChange={(e) => setOutfit(e.target.value)} className="w-80 rounded border px-2 py-1" />
        </label>
        <label className="flex items-center gap-2">{t('newUniform')}  {/* 新制服 */}
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
        </label>
        <button onClick={generate} className="rounded bg-sky-700 px-4 py-1 text-white">OK</button>   {/* queue renders */}
        {msg && <span className="text-slate-600">{msg}</span>}       {/* result */}
      </div>
      {error && <div className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}   {/* last error */}
      {/* one row per maid; the table fits its content (owner 2026-11-24) */}
      <table className="w-auto bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>
            <th className="border-b p-2">#</th>
            <th className="border-b p-2"><input type="checkbox" checked={allTicked} onChange={tickAll} /></th>
            <th className="border-b p-2">{t('headshot')}</th>
            {['registry', 'archetype', 'name'].map((c) => <th key={c} className="border-b p-2">{tm(c)}</th>)}
            <th className="border-b p-2">{t('outfits')}</th>
            <th className="border-b p-2">{t('statusCol')}</th>
            <th className="border-b p-2">{t('time')}</th>
            <th className="border-b p-2">{t('action')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => { const m = maids[r.maid]; return (
            <tr key={r.maid} className="border-b">
              <td className="p-2 text-slate-500">{i + 1}</td>
              <td className="p-2"><input type="checkbox" checked={ticked.has(r.maid)} onChange={() => tick(r.maid)} /></td>
              <td className="p-2">
                <button onClick={() => setGallery({ maid: r.maid, start: r.pics.indexOf(r.head) })}
                        className="block h-16 w-16 overflow-hidden rounded-full border">
                  <img src={`/api/v1/admin/assets/${r.head.id}/file`} alt="" loading="lazy"
                       className="h-full w-full scale-[3.2] object-cover object-top" style={{ transformOrigin: '50% 4%' }} />
                </button>
              </td>
              <td className="p-2 font-mono">{m?.registry_no ?? '—'}</td>
              <td className="p-2">{m?.archetype ?? '—'}</td>
              <td className="p-2">{m?.default_name || '—'}</td>
              <td className="p-2 text-center">{r.pics.length}</td>
              <td className="p-2">{statusText(r)}</td>
              <td className="p-2">{new Date(r.last).toLocaleString()}</td>
              <td className="p-2">
                {(r.n.pending || r.n.rejected) ? (
                  <button disabled={!ticked.size} onClick={() => bulk('approve')}
                          className="mr-1 rounded bg-emerald-600 px-2 py-1 text-xs text-white disabled:opacity-40">{t('approve')}</button>) : null}
                {(r.n.pending || r.n.approved) ? (
                  <button disabled={!ticked.size} onClick={() => bulk('reject')}
                          className="rounded bg-rose-600 px-2 py-1 text-xs text-white disabled:opacity-40">{t('reject')}</button>) : null}
              </td>
            </tr>); })}
        </tbody>
      </table>
      {rows.length === 0 && !error && <div className="mt-2 text-sm text-slate-500">{t('empty')}</div>}   {/* 沒有素材 */}
      {open && (
        <MaidGallery items={open.pics} start={Math.max(gallery!.start, 0)}   // her pictures, oldest first
                     title={maids[open.maid]?.registry_no ?? ''} labels={{ approve: t('approve'), reject: t('reject') }}
                     onReview={(id, action) => send([id], action)}   // one picture, from its top-right buttons
                     onClose={() => setGallery(null)} />)}
    </div>
  );
}
