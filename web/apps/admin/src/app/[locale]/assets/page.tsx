'use client';                                                        // admin page runs in the browser
// 女僕素材: one row per maid. Filters (all / approved / rejected, counted in maids), a "new outfit" block (text,
// uniform photo, OK), and per row: #, tick, headshot (click = Embla gallery with approve/reject on each picture),
// registry no, persona, default name, outfit count, status counts, latest time, action on the ticked maids.
import { useCallback, useEffect, useMemo, useState } from 'react';  // state, memo
import { useLocale, useTranslations } from 'next-intl';             // ui text, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import MaidGallery from '@/components/MaidGallery';                  // the pop-up carousel
import Breadcrumbs from '@/components/Breadcrumbs';
import OutfitsTab from './OutfitsTab';
import PoseStatus from './PoseStatus';                               // custom tab: who has which pose pictures (owner 11-29)
import Link from 'next/link';
import Pager, { pageOf, usePageSize } from '@/components/Pager';   // paging (setting admin_page_size)
import HeadshotBox from './HeadshotBox';                            // 大頭照產女僕 (owner 12-02)
import { JobBar, useJobs } from '@/components/useJobs';           // progress by job id, every 10 s, survives a refresh                  // 後台 › section › page

type Asset = { id: string; kind: string; status: string; style?: string | null; maid_id?: string | null;   // one picture
               created_at: number; reviewed_at?: number | null;   // times
               variant?: string | null; outfit_kind?: string | null };   // pose picture (variant) / her clothes (0032)
const CLOTHES = ['uniform', 'casual', 'battle_suit', 'poses'] as const;   // maids list columns (owner 11-29)
const inGroup = (a: Asset, g: string) => (g === 'poses' ? !!a.variant : !a.variant && a.outfit_kind === g);   // which column a picture counts in
type Maid = { id: string; archetype: string; registry_no: string; default_name?: string | null; labels?: string[] };   // pool row
type Row = { maid: string; pics: Asset[]; head: Asset; n: Record<string, number>; last: number };   // one maid's row
const FILTERS = ['all', 'approved', 'rejected'] as const;            // owner: ALL default, then approved, rejected
const STATES = ['approved', 'pending', 'rejected'] as const;         // order shown in the status column
type Filter = (typeof FILTERS)[number];                              // one of them
type Name4 = Record<string, string>;                                 // {en, ja, zh_tw, zh_cn}
type TeamOpts = { layouts: { code: string; name: Name4; slots: number }[]; turns: { code: string; name: Name4 }[] };   // GET /team-layouts

export default function AssetsPage() {                               // the page
  const t = useTranslations('assets');                               // asset texts
  const tm = useTranslations('maids');                               // column names shared with the pool page
  const [all, setAll] = useState<Asset[]>([]);                       // every maid picture
  const [maids, setMaids] = useState<Record<string, Maid>>({});      // pool by id
  const [filter, setFilter] = useState<Filter>('all');               // default = all
  const [ticked, setTicked] = useState<Set<string>>(new Set());      // ticked maid ids
  const [outfit, setOutfit] = useState('');                          // "new outfit" text
  const [suits, setSuits] = useState<{ code: string; name: string; names?: Record<string, string>; kind: string; active: boolean }[]>([]);   // Outfits tab rows
  const [uniformCode, setUniformCode] = useState('');              // chosen uniform ('' = none)
  const [battleCode, setBattleCode] = useState('');                // chosen battle suit ('' = none)
  const [sets, setSets] = useState(1);                               // "new maids": sets of 4
  type G = { queued: number; running: number };
  const [queue, setQueue] = useState<{ maid: G; custom: G } | null>(null);   // the queue by tab (owner 11-29: shown once)
  const [gallery, setGallery] = useState<{ maid: string; start: number; group?: string } | null>(null);   // open pop-up (group: one column only)
  const [msg, setMsg] = useState('');                                // last result line
  const [error, setError] = useState('');                            // last API error
  const useLocaleTag = useLocale();                                  // zh-TW (links)
  const lang = useLocaleTag.replace('-', '_').toLowerCase();         // zh-TW -> zh_tw (name keys)
  const size = usePageSize();
  const [page, setPage] = useState(0);
  const [poseSets, setPoseSets] = useState<{ code: string; name: Name4 }[]>([]);   // GET /pose-sets (07)
  const [poseSet, setPoseSet] = useState('stand');
  const [teamOpts, setTeamOpts] = useState<TeamOpts>({ layouts: [], turns: [] });   // layouts + turn choices
  const [layout, setLayout] = useState('');                          // chosen layout code
  const [teamOutfit, setTeamOutfit] = useState('');                  // team shot by outfit (owner 11-29): '' = any, 'casual', or an outfit code
  const [wearers, setWearers] = useState<{ maid_id: string; variants: string[] }[]>([]);   // GET /outfits/{code}/maids
  const [wearCount, setWearCount] = useState<Record<string, number>>({});   // outfit code -> maids with approved pose pictures (dropdown (x))
  useEffect(() => {                                                  // who has approved pose pictures in the picked outfit
    if (!teamOutfit) { setWearers([]); return; }
    api<typeof wearers>(`/outfits/${encodeURIComponent(teamOutfit)}/maids`).then(setWearers).catch((e) => setError(e.message));
  }, [teamOutfit]);
  const [teams, setTeams] = useState<Asset[]>([]);                   // team pictures (kind team)
  const [teamAt, setTeamAt] = useState<number | null>(null);        // team picture open in the pop-up (owner 11-29: no new tab)
  const [tab, setTab] = useState<'gen' | 'shots' | 'outfits'>('gen');   // 編輯 / 自訂素材 / 服裝 (owner 11-29)
  useEffect(() => { const q = new URLSearchParams(window.location.search).get('tab'); if (q === 'shots' || q === 'outfits') setTab(q); }, []);   // ?tab=shots|outfits
  useEffect(() => {                                                  // one count per option, fresh when the tab or the outfits change
    if (tab !== 'shots') return;
    const codes = ['casual', ...suits.filter((o) => o.active).map((o) => o.code)];
    Promise.all(codes.map((c) => api<unknown[]>(`/outfits/${encodeURIComponent(c)}/maids`).then((xs) => [c, xs.length] as const).catch(() => [c, 0] as const)))
      .then((xs) => setWearCount(Object.fromEntries(xs)));
  }, [tab, suits, teams]);
  const pick = (x: 'gen' | 'shots' | 'outfits') => {                 // switch tab, keep it in the URL
    setTab(x);
    setTicked(new Set());                                          // picks of one tab never reach the other
    window.history.replaceState(null, '', x === 'gen' ? window.location.pathname : `?tab=${x}`);   // reload stays here
  };

  useEffect(() => { api<typeof suits>('/outfits').then(setSuits).catch(() => setSuits([])); }, [tab]);   // outfits for the dropdowns, fresh on tab change

  const load = useCallback(() => {                                   // pictures + maids
    setError('');                                                    // fresh start
    api<Asset[]>('/assets?limit=1000').then((xs) => setAll(xs.filter((a) => a.maid_id))).catch((e) => setError(e.message));   // maid pictures only
    api<Asset[]>('/assets?kind=team&limit=100').then(setTeams).catch((e) => setError(e.message));   // team pictures
    api<TeamOpts>('/team-layouts').then((o) => { setTeamOpts(o); setLayout((l) => l || o.layouts[0]?.code || ''); }).catch((e) => setError(e.message));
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
  const [sort, setSort] = useState<{ key: string; asc: boolean }>({ key: 'time', asc: false });   // owner 11-29: sortable list (default newest first)
  const sortVal = (r: Row, key: string): string | number => {        // the value a column sorts by
    const m = maids[r.maid];
    if (key === 'registry') return m?.registry_no ?? '';
    if (key === 'archetype') return m?.archetype ?? '';
    if (key === 'name') return m?.default_name ?? '';
    if (key === 'labels') return (m?.labels ?? []).length;
    if (key === 'outfits') return r.pics.length;
    if (key === 'status') return r.n.pending || 0;                   // most waiting for review first (descending)
    if ((CLOTHES as readonly string[]).includes(key)) return r.pics.filter((a) => inGroup(a, key)).length;
    return r.last;                                                   // time
  };
  const rows = useMemo(() => {                                       // shown: filtered, then sorted by the clicked column
    const xs = filter === 'all' ? byMaid : byMaid.filter((r) => r.n[filter]);
    return [...xs].sort((a, b) => {
      const x = sortVal(a, sort.key), y = sortVal(b, sort.key);
      const c = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
      return sort.asc ? c : -c;
    });
  }, [byMaid, filter, sort, maids]);   // eslint-disable-line react-hooks/exhaustive-deps
  const sortBy = (key: string) => { setSort((o) => ({ key, asc: o.key === key ? !o.asc : true })); setPage(0); };   // same column again: reverse
  const arrow = (key: string) => (sort.key === key ? (sort.asc ? ' ▲' : ' ▼') : '');
  const count = (f: Filter) => (f === 'all' ? byMaid.length : byMaid.filter((r) => r.n[f]).length);   // maids per tab
  const allTicked = rows.length > 0 && rows.every((r) => ticked.has(r.maid));   // header box state
  const tickAll = () => setTicked(allTicked ? new Set() : new Set(rows.map((r) => r.maid)));   // all shown on / off
  const [pickOpen, setPickOpen] = useState(false);                  // 選女僕 pop-up
  type Label = { id: string; name: Name4; count: number };
  const [labels, setLabels] = useState<Label[]>([]);                 // GET /labels (owner 11-29)
  const [newLabel, setNewLabel] = useState('');                      // 新標籤 name (zh_tw)
  const [useLabel, setUseLabel] = useState('');                      // label to put on / take off
  const [pp, setPp] = useState(0);                                   // 選女僕 page
  const [want, setWant] = useState<Set<string>>(new Set());          // 選女僕 filter: any of these labels ('' = all)
  const loadLabels = useCallback(() => api<Label[]>('/labels').then((ls) => { setLabels(ls); setUseLabel((u) => u || ls[0]?.id || ''); }).catch((e) => setError(e.message)), []);
  useEffect(() => { loadLabels(); }, [loadLabels]);
  const lname = (id: string) => { const l = labels.find((x) => x.id === id); return l ? (l.name[lang] || l.name.zh_tw) : ''; };
  const addLabel = async () => {                                     // a new label
    try { await api('/labels', { method: 'POST', body: JSON.stringify({ name: { zh_tw: newLabel.trim() } }) }); setNewLabel(''); loadLabels(); }
    catch (e) { setError((e as Error).message); }
  };
  const tagMaids = async (on: boolean) => {                          // put on / take off the ticked maids
    try { await api('/maids/labels', { method: 'POST', body: JSON.stringify({ maid_ids: [...ticked], label_id: useLabel, on }) }); load(); loadLabels(); }
    catch (e) { setError((e as Error).message); }
  };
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
  const del = async (id: string) => {                                // 刪除: the maid with all her pictures and data
    if (!window.confirm(t('deleteConfirm', { no: maids[id]?.registry_no ?? id.slice(0, 8) }))) return;   // ask first
    try {
      const r = await api<{ assets: number }>(`/maids/${id}`, { method: 'DELETE' });   // rows, ai-02, S3, JSON
      setMsg(t('deleted', { n: r.assets })); load();                 // 已刪除（圖 n 張）, read again
    } catch (e) { setError((e as Error).message); }                  // e.g. 409 in a player's candidates
  };
  const bulk = (action: 'approve' | 'reject') => {                   // action column: every matching picture of the ticked maids
    const target = action === 'approve' ? 'approved' : 'rejected';   // the status they will get
    const ids = byMaid.filter((r) => ticked.has(r.maid)).flatMap((r) => r.pics).filter((p) => p.status !== target).map((p) => p.id);
    send(ids, action).then(() => setTicked(new Set()));              // done with these
  };

  const [sending, setSending] = useState(false);                   // between OK and the reply
  const [skipped, setSkipped] = useState<string[]>([]);              // maids left out (no approved picture)
  const generate = async () => {                                     // OK: new outfit for the ticked maids
    const maidIds = [...ticked];                                     // ticked rows are maids
    if (!maidIds.length) { setError(t('noneTicked')); return; }      // tick first
    const codes = [uniformCode, battleCode].filter(Boolean);         // chosen uniform and / or battle suit (owner 11-29)
    if (!outfit.trim() && !codes.length) { setError(t('noOutfit')); return; }   // words or an outfit needed
    setError(''); setMsg(''); setSkipped([]); setSending(true);      // fresh; OK off until queued (owner 11-30: no double click)
    try {
      const ids: string[] = [], sk: string[] = [];                   // queued job ids, skipped maid ids (over the outfits)
      for (const outfit_code of (codes.length ? codes : [null])) {   // one call per chosen outfit; none = the typed words only
        const r = await api<{ queued: string[]; skipped: string[] }>('/maids/render', {   // queue the jobs
          method: 'POST', body: JSON.stringify({ maid_ids: maidIds, outfit_text: outfit.trim(), ref_path: null, outfit_code }) });
        ids.push(...r.queued); sk.push(...r.skipped);
      }
      outfitJobs.start(ids);                                         // progress bar (owner 11-30)
      setSkipped([...new Set(sk)]);                                  // who was left out, by name
      setTicked(new Set());                                          // done with these
    } catch (e) { setError((e as Error).message); }                  // show it
    finally { setSending(false); }                                   // OK on again
  };

  const done = (k: string) => (n: number, f: number) => setMsg(t('jobsDone', { what: t(k), n, f }));   // 完成 n、失敗 f
  const outfitJobs = useJobs('outfit', () => load(), done('outfitWhat'));   // 換服裝 (owner 11-30: a bar like the others)
  const outfitBar = (d: number, n: number, _a: unknown, f: number, b: { runningN?: number; queuedN?: number }) =>
    t('outfitBar', { n, d, r: b.runningN ?? 0, q: b.queuedN ?? 0, f });   // 換服裝：共 2 張｜已完成 0｜繪製中 1｜排隊中 1
  const genJobs = useJobs('gen', () => load(), done('generate'));    // 產生新女僕
  const poseJobs = useJobs('poses', () => load(), done('poseGo'));   // 產姿勢圖
  const teamJobs = useJobs('team', () => load(), done('teamGo'));    // 合照
  const gen = genJobs.batch;
  const [starting, setStarting] = useState(false);                   // between the click and the reply
  const genMaids = async () => {                                     // 產生新女僕: sets x 4 maids picked from traits (POST /maids/global), a picture each
    if (gen || starting) return;                                     // one run at a time
    setError(''); setMsg(''); setStarting(true);                     // button off from the click on
    try {
      const r = await api<{ maids: string[]; queued: string[] }>('/maids/global', { method: 'POST', body: JSON.stringify({ count: sets * 4 }) });
      genJobs.start(r.queued);                                       // progress of these jobs
    } catch (e) { setError((e as Error).message); }
    finally { setStarting(false); }
  };

  useEffect(() => {                                                  // the queue, one line for both tabs
    const look = () => api<{ maid: G; custom: G }>('/maids/render/status')
      .then((st) => setQueue(st.maid.queued + st.maid.running + st.custom.queued + st.custom.running ? st : null)).catch(() => {});
    look(); const id = setInterval(look, 10000);                     // every 10 s (owner 11-29)
    return () => clearInterval(id);
  }, []);

  const slots = teamOpts.layouts.find((l) => l.code === layout)?.slots ?? 0;   // maids the layout needs
  useEffect(() => { api<{ code: string; name: Name4 }[]>('/pose-sets').then(setPoseSets).catch(() => {}); }, []);
  const genPoses = async () => {                                     // POST /maids/poses (07): pictures of the ticked maids in a pose set
    setError(''); setMsg('');
    try {
      const r = await api<{ queued: string[]; skipped: string[] }>('/maids/poses', { method: 'POST', body: JSON.stringify({ maid_ids: [...ticked], set: poseSet, outfit_code: teamOutfit || null }) });   // from her main picture in the picked outfit
      setMsg(t('poseQueued', { n: r.queued.length, m: r.skipped.length }));
      poseJobs.start(r.queued);                                      // progress of these jobs
    } catch (e) { setError((e as Error).message); }
  };
  const genTeam = async () => {                                      // 產合照: the ticked maids, in tick order = slot order
    const ids = [...ticked];                                         // Set keeps tick order
    if (ids.length !== slots) { setError(t('teamCount', { n: slots })); return; }   // one maid per slot
    setError(''); setMsg('');                                        // fresh
    try {
      const r = await api<{ queued: string | string[] }>('/maids/team', { method: 'POST', body: JSON.stringify({ maid_ids: ids, layout, outfit_code: teamOutfit || null }) });   // everyone in the picked outfit
      setMsg(t('teamQueued'));                                       // 已排入合照
      teamJobs.start(([] as string[]).concat(r.queued));             // progress of this job
    } catch (e) { setError((e as Error).message); }                  // show it
  };

  const toggleLabel = (id: string) => {                              // pick / unpick a label in the pop-up (owner 11-29)
    const on = !want.has(id);
    const next = new Set(want); if (on) next.add(id); else next.delete(id); setWant(next);
    const has = (mid: string, ls: Set<string>) => (maids[mid]?.labels ?? []).some((x) => ls.has(x));
    setTicked((s) => {                                               // ticks follow the labels; order = list order
      const n = new Set(s);
      byMaid.filter((r) => r.n.approved).forEach((r) => {
        if (on && has(r.maid, new Set([id]))) n.add(r.maid);         // label on: tick its maids
        if (!on && has(r.maid, new Set([id])) && !has(r.maid, next)) n.delete(r.maid);   // label off: untick, unless another picked label keeps her
      });
      return n;
    });
    setPp(0);
  };
  const delShot = async (id: string) => {                            // 自訂素材: delete one picture (owner 11-29)
    if (!window.confirm(t('deleteShotConfirm'))) return;             // ask first
    try { await api(`/assets/${id}`, { method: 'DELETE' }); load(); } catch (e) { setError((e as Error).message); }
  };
  const bar = (d: number, n: number, a: { maid: number; custom: number }, f: number) => t('jobsBar', { d, n, am: a.maid, ac: a.custom, f });   // 5／12，前面還有 8 個，失敗 0
  const statusText = (r: Row) => STATES.filter((s) => r.n[s]).map((s) => `${t(`status.${s}`)} ${r.n[s]}`).join('、');   // 已核准 2、已退回 1
  const openRow = gallery ? byMaid.find((r) => r.maid === gallery.maid) : undefined;   // the maid in the pop-up
  const open = openRow && { ...openRow, pics: gallery?.group ? openRow.pics.filter((a) => inGroup(a, gallery.group as string)) : openRow.pics };   // one column's pictures

  return (
    <div>
      <Breadcrumbs items={[{ label: t('title') }]} />
      {/* 女僕素材 */}
      <h1 className="mb-3 text-lg font-bold">{t('title')}</h1>
      <div className="mb-3 flex border-b text-sm">                    {/* 3 tabs */}
        {(['gen', 'shots', 'outfits'] as const).map((x) => (
          <button key={x} onClick={() => pick(x)}
                  className={`-mb-px border-b-2 px-4 py-2 ${tab === x ? 'border-sky-700 font-medium text-sky-700' : 'border-transparent text-slate-500'}`}>
            {t(`tab.${x}`)}</button>))}                              {/* 女僕產生 / 自訂素材 */}
      </div>
      {queue && <div className="mb-3 text-sm text-slate-500">{t('queueNow', { mq: queue.maid.queued, mr: queue.maid.running, cq: queue.custom.queued, cr: queue.custom.running })}</div>}{/* the queue, once */}
      {tab === 'gen' && (<>                                          {/* tab 1: maid generation */}
      <HeadshotBox reload={load} />                                  {/* owner 12-02: photo -> new maid + her head */}
      <div className="mb-3 flex gap-2">                              {/* row 1: filters */}
        {FILTERS.map((f) => (
          <button key={f} onClick={() => { setFilter(f); setTicked(new Set()); }}   // switch, clear ticks
                  className={`rounded px-3 py-1 text-sm ${f === filter ? 'bg-slate-800 text-white' : 'border bg-white'}`}>
            {t(`filter.${f}`)} ({count(f)})                          {/* e.g. 已核准 (4) */}
          </button>))}
      </div>
      <div className="mb-3 flex flex-wrap items-center gap-2 rounded border bg-white p-3 text-sm">   {/* labels (owner 11-29) */}
        <span>{t('labels')}</span>
        {labels.map((l) => <span key={l.id} className="rounded-full border px-2">{l.name[lang] || l.name.zh_tw}（{l.count}）</span>)}
        <input value={newLabel} onChange={(e) => setNewLabel(e.target.value)} placeholder={t('newLabel')} className="ml-2 w-32 rounded border px-2 py-1" />
        <button onClick={addLabel} disabled={!newLabel.trim()} className="rounded border px-2 py-1 disabled:opacity-40">＋</button>
        <span className="ml-4">{t('labelTicked')}</span>
        <select value={useLabel} onChange={(e) => setUseLabel(e.target.value)} className="rounded border px-2 py-1">
          {labels.map((l) => <option key={l.id} value={l.id}>{l.name[lang] || l.name.zh_tw}</option>)}</select>
        <button onClick={() => tagMaids(true)} disabled={!ticked.size || !useLabel} className="rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-40">{t('labelOn')}</button>
        <button onClick={() => tagMaids(false)} disabled={!ticked.size || !useLabel} className="rounded border px-3 py-1 disabled:opacity-40">{t('labelOff')}</button>
      </div>
      <div className={`mb-3 flex items-center gap-3 rounded border bg-white p-3 text-sm ${ticked.size ? 'opacity-40' : ''}`}>   {/* row 2: new maids; off while any maid is ticked */}
        <span>{t('genNew')}</span>                                   {/* 產生新女僕 */}
        <input type="number" min={1} max={25} value={sets} disabled={ticked.size > 0}
               onChange={(e) => setSets(Math.max(1, Math.min(25, Number(e.target.value) || 1)))} className="w-20 rounded border px-2 py-1" />
        <span>× 4</span>                                             {/* sets of four */}
        <button onClick={genMaids} disabled={ticked.size > 0 || !!gen || starting} className="rounded bg-sky-700 px-4 py-1 text-white disabled:cursor-not-allowed disabled:opacity-50">
          {gen || starting ? t('generating') : t('generate')}</button>
        {gen && <JobBar b={gen} label={bar} />}                     {/* progress */}
      </div>
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded border bg-white p-3 text-sm">   {/* row 3: new outfit */}
        <label className="flex items-center gap-2">{t('newOutfit')}   {/* 新服裝 */}
          <input value={outfit} onChange={(e) => setOutfit(e.target.value)} className="w-80 rounded border px-2 py-1" />
        </label>
        {(['uniform', 'battle_suit'] as const).map((k) => (         // 制服 / 戰鬥服 dropdowns (owner 11-29), from the Outfits tab
          <label key={k} className="flex items-center gap-2">{t(`outfits.kind.${k}`)}
            <select value={k === 'uniform' ? uniformCode : battleCode} onChange={(e) => (k === 'uniform' ? setUniformCode : setBattleCode)(e.target.value)}
                    className="rounded border px-2 py-1">
              <option value="">{t('outfitNone')}</option>
              {suits.filter((o) => o.kind === k && o.active).map((o) => <option key={o.code} value={o.code}>{o.names?.[lang] || o.name}</option>)}
            </select>
          </label>))}
        <button onClick={generate} disabled={sending} className="rounded bg-sky-700 px-4 py-1 text-white disabled:opacity-40">OK</button>   {/* queue renders */}
        {outfitJobs.batch && <JobBar b={outfitJobs.batch} label={outfitBar} />}   {/* progress (owner 11-30) */}
        {skipped.length > 0 && <span className="text-red-700">{t('skippedWho', { n: skipped.length,
          who: skipped.map((id) => maids[id]?.default_name || maids[id]?.registry_no || id.slice(0, 8)).join('、') })}</span>}
      </div>
      </>)}
      {tab === 'shots' && (                                          /* 選女僕: pop-up list with a search box (owner 11-29) */
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded border bg-white p-3 text-sm">
        <button onClick={() => setPickOpen(true)} className="rounded bg-slate-800 px-4 py-1 text-white">{t('pickMaids')}</button>
        <span className="text-slate-600">{[...ticked].map((id, k) => `${k + 1}. ${maids[id]?.default_name || maids[id]?.registry_no || id.slice(0, 8)}`).join('  ') || '—'}</span>
      </div>)}
      {pickOpen && (<div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={() => setPickOpen(false)}>   {/* outside click closes */}
        <div className="relative max-h-[85vh] w-[34rem] overflow-auto rounded bg-white p-4 pt-10 text-sm" onClick={(e) => e.stopPropagation()}>
          <button onClick={() => setPickOpen(false)} aria-label="close"
                  className="absolute right-2 top-2 rounded px-2 text-lg text-slate-500 hover:bg-slate-100">×</button>
          <div className="mb-2 flex flex-wrap gap-1">                {/* labels: pick one or more (none = every maid) */}
            {labels.map((l) => <button key={l.id} onClick={() => toggleLabel(l.id)}
                     className={`rounded-full px-3 py-1 ${want.has(l.id) ? 'bg-sky-700 text-white' : 'border bg-white'}`}>{l.name[lang] || l.name.zh_tw}（{l.count}）</button>)}
            {!labels.length && <span className="text-slate-500">{t('noLabels')}</span>}
          </div>
          {(() => { const list = byMaid.filter((r) => r.n.approved && (!want.size || (maids[r.maid]?.labels ?? []).some((x) => want.has(x)))); return (<>   {/* approved main picture + any picked label */}
            {pageOf(list, pp, size).map((r) => { const k = [...ticked].indexOf(r.maid); const a = r.pics.find((x) => x.status === 'approved') ?? r.head; return (
              <label key={r.maid} className="flex cursor-pointer items-center gap-2 border-b py-1">
                <input type="checkbox" checked={k >= 0} onChange={() => tick(r.maid)} />
                <img src={`/api/v1/admin/assets/${a.id}/thumb?size=96&crop=head`} alt="" loading="lazy" className="h-10 w-10 rounded-full object-cover object-top" />
                <span>{maids[r.maid]?.default_name || '—'}</span><span className="font-mono text-xs text-slate-400">{maids[r.maid]?.registry_no}</span>
                {k >= 0 && <span className="ml-auto rounded bg-sky-600 px-1 text-white">{k + 1}</span>}   {/* slot no. */}
              </label>); })}
            <Pager page={pp} size={size} total={list.length} onPage={setPp} />
          </>); })()}
        </div></div>)}
      {tab === 'shots' && (                                          /* tab 2: custom shots (team now, fight scenes later) */
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded border bg-white p-3 text-sm">   {/* row 4: team picture */}
        <span>{t('teamTitle')}</span>                                 {/* 合照 */}
        <select value={teamOutfit} onChange={(e) => setTeamOutfit(e.target.value)} className="rounded border px-2 py-1">   {/* 服裝 (owner 11-29) */}
          <option value="">{t('teamAnyOutfit')}</option>
          <option value="casual">{t('clothes.casual')} ({wearCount.casual ?? 0})</option>
          {suits.filter((o) => o.active).map((o) => <option key={o.code} value={o.code}>{t(`clothes.${o.kind}`)}：{o.names?.[lang] || o.name} ({wearCount[o.code] ?? 0})</option>)}
        </select>
        <select value={layout} onChange={(e) => setLayout(e.target.value)} className="rounded border px-2 py-1">   {/* 版面 */}
          {teamOpts.layouts.map((l) => <option key={l.code} value={l.code}>{l.name[lang] || l.code}</option>)}
        </select>
        <span className="text-slate-600">{[...ticked].map((id, k) => `${k + 1}. ${maids[id]?.default_name || maids[id]?.registry_no || id.slice(0, 8)}`).join('  ')}</span>   {/* tick order = slot order */}
        <button onClick={genTeam} disabled={ticked.size !== slots || !!teamJobs.batch} className="rounded bg-sky-700 px-4 py-1 text-white disabled:opacity-40">{t('teamGo')}</button>
        <span className="text-slate-500">{t('teamHint', { n: slots })}</span>   {/* 依勾選順序；第 2 位在中間 */}
        {teamJobs.batch && <JobBar b={teamJobs.batch} label={bar} />}   {/* progress */}
        {teamOutfit && (<div className="basis-full">                    {/* maids who wear it: click to tick (tick order = slot order) */}
          <span className="mr-2 text-slate-500">{t('teamWearers', { n: wearers.length })}</span>
          {wearers.map((w) => (
            <button key={w.maid_id} onClick={() => setTicked((s0) => { const n = new Set(s0); if (n.has(w.maid_id)) n.delete(w.maid_id); else n.add(w.maid_id); return n; })}
                    className={`mb-1 mr-1 rounded-full border px-2 ${ticked.has(w.maid_id) ? 'border-sky-700 bg-sky-700 text-white' : ''}`}>
              {maids[w.maid_id]?.default_name || maids[w.maid_id]?.registry_no || w.maid_id.slice(0, 8)}
              <span className="ml-1 text-xs opacity-70">{w.variants.join(' ')}</span></button>))}
        </div>)}
      </div>)}
      {tab === 'shots' && (                                          /* 產姿勢組 (07): stand / fight × 3 angles per ticked maid */
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded border bg-white p-3 text-sm">
        <span>{t('poseTitle')}</span>
        <select value={poseSet} onChange={(e) => setPoseSet(e.target.value)} className="rounded border px-2 py-1">
          {poseSets.map((x) => <option key={x.code} value={x.code}>{x.name[lang] || x.code}</option>)}</select>
        <button onClick={genPoses} disabled={!ticked.size || !!poseJobs.batch} className="rounded bg-sky-700 px-4 py-1 text-white disabled:opacity-40">{t('poseGo')}</button>
        <span className="text-slate-500">{t('poseHint')}</span>
        {poseJobs.batch && <JobBar b={poseJobs.batch} label={bar} />}   {/* progress */}
      </div>)}
      {msg && <div className="mb-3 rounded bg-slate-100 p-2 text-sm text-slate-700">{msg}</div>}   {/* last result, both tabs */}
      {error && <div className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}   {/* last error */}
      {/* one row per maid; the table fits its content (owner 2026-11-24); 女僕產生 only (owner 11-29) */}
      {tab === 'gen' && (<>
      <table className="w-auto bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>
            <th className="border-b p-2">#</th>
            <th className="border-b p-2"><input type="checkbox" checked={allTicked} onChange={tickAll} /></th>
            <th className="border-b p-2">{t('headshot')}</th>
            {['registry', 'archetype', 'name'].map((c) => <th key={c} onClick={() => sortBy(c)} className="cursor-pointer select-none border-b p-2">{tm(c)}{arrow(c)}</th>)}
            <th onClick={() => sortBy('labels')} className="cursor-pointer select-none border-b p-2">{t('labels')}{arrow('labels')}</th>
            <th onClick={() => sortBy('outfits')} className="cursor-pointer select-none border-b p-2">{t('outfitsCol')}{arrow('outfits')}</th>
            {CLOTHES.map((g) => <th key={g} onClick={() => sortBy(g)} className="cursor-pointer select-none border-b p-2">{t(`clothes.${g}`)}{arrow(g)}</th>)}
            <th onClick={() => sortBy('status')} className="cursor-pointer select-none border-b p-2">{t('statusCol')}{arrow('status')}</th>
            <th onClick={() => sortBy('time')} className="cursor-pointer select-none border-b p-2">{t('time')}{arrow('time')}</th>
            <th className="border-b p-2">{t('action')}</th>
          </tr>
        </thead>
        <tbody>
          {pageOf(rows, page, size).map((r, i) => { const m = maids[r.maid]; return (
            <tr key={r.maid} className="border-b">
              <td className="p-2 text-slate-500">{i + 1}</td>
              <td className="p-2"><input type="checkbox" checked={ticked.has(r.maid)} onChange={() => tick(r.maid)} /></td>
              <td className="p-2">
                <button onClick={() => setGallery({ maid: r.maid, start: r.pics.indexOf(r.head) })}
                        className="block h-16 w-16 overflow-hidden rounded-full border">
                  <img src={`/api/v1/admin/assets/${r.head.id}/thumb?size=160&crop=head`} alt="" loading="lazy"
                       className="h-full w-full object-cover" />   {/* owner 12-02: the server already cropped the head: show it as is */}
                </button>
              </td>
              <td className="p-2 font-mono">{m?.registry_no ?? '—'}</td>
              <td className="p-2">{m?.archetype ?? '—'}</td>
              <td className="p-2"><Link href={`/${useLocaleTag}/maids/${r.maid}`} className="text-sky-700 underline">{m?.default_name || '—'}</Link></td>
              <td className="p-2">{(m?.labels ?? []).map((x) => <span key={x} className="mr-1 rounded-full bg-slate-100 px-2 text-xs">{lname(x)}</span>)}</td>
              <td className="p-2 text-center">{r.pics.length}</td>
              {CLOTHES.map((g) => {                                        // X(y): all pictures of this kind (pending ones); click = pop-up
                const ps = r.pics.filter((a) => inGroup(a, g)); const pend = ps.filter((a) => a.status === 'pending').length;
                return <td key={g} className="p-2 text-center">{ps.length
                  ? <button className="text-sky-700 underline" onClick={() => setGallery({ maid: r.maid, start: 0, group: g })}>{ps.length}({pend})</button>
                  : <span className="text-slate-300">0</span>}</td>;
              })}
              <td className="p-2">{statusText(r)}</td>
              <td className="p-2">{new Date(r.last).toLocaleString()}</td>
              <td className="p-2">
                {(r.n.pending || r.n.rejected) ? (
                  <button disabled={!ticked.size} onClick={() => bulk('approve')}
                          className="mr-1 rounded bg-emerald-600 px-2 py-1 text-xs text-white disabled:opacity-40">{t('approve')}</button>) : null}
                {(r.n.pending || r.n.approved) ? (
                  <button disabled={!ticked.size} onClick={() => bulk('reject')}
                          className="rounded bg-rose-600 px-2 py-1 text-xs text-white disabled:opacity-40">{t('reject')}</button>) : null}
                {tab === 'gen' && (                                   /* 刪除: tab 1 only (owner 11-29) */
                  <button onClick={() => del(r.maid)} className="ml-1 rounded bg-slate-700 px-2 py-1 text-xs text-white">{t('delete')}</button>)}
              </td>
            </tr>); })}
        </tbody>
      </table>
      <Pager page={page} size={size} total={rows.length} onPage={setPage} />
      {rows.length === 0 && !error && <div className="mt-2 text-sm text-slate-500">{t('empty')}</div>}   {/* 沒有素材 */}
      </>)}
      {tab === 'shots' && teams.length > 0 && (<div className="mt-6">                   {/* team pictures, newest first */}
        <h2 className="mb-2 font-bold">{t('teamTitle')}</h2>
        <div className="flex flex-wrap gap-3">
          {[...teams].sort((x, y) => y.created_at - x.created_at).map((a, k) => (
            <div key={a.id} className="w-48 rounded border bg-white p-2 text-xs">
              <button onClick={() => setTeamAt(k)} className="block w-full">   {/* the same pop-up as the maids (approve / reject) */}
                <img src={`/api/v1/admin/assets/${a.id}/thumb?size=400&crop=fit`} alt="" loading="lazy" className="w-full" /></button>
              <div className="mt-1">{t(`status.${a.status}`)} · {new Date(a.created_at).toLocaleString()}</div>
              {a.status !== 'approved' && <button onClick={() => send([a.id], 'approve')} className="mr-1 mt-1 rounded bg-emerald-600 px-2 py-1 text-white">{t('approve')}</button>}
              {a.status !== 'rejected' && <button onClick={() => send([a.id], 'reject')} className="mt-1 rounded bg-rose-600 px-2 py-1 text-white">{t('reject')}</button>}
              {a.status !== 'approved' && <button onClick={() => delShot(a.id)}   // approved ones cannot be deleted (API rule)
                  className="ml-1 mt-1 rounded bg-slate-700 px-2 py-1 text-white">{t('delete')}</button>}
            </div>))}
        </div>
      </div>)}
      {open && (
        <MaidGallery items={open.pics} start={Math.max(gallery!.start, 0)}   // her pictures, oldest first
                     title={maids[open.maid]?.registry_no ?? ''} labels={{ approve: t('approve'), reject: t('reject') }}
                     onReview={(id, action) => send([id], action)}   // one picture, from its top-right buttons
                     onClose={() => setGallery(null)} />)}
      {teamAt !== null && teams.length > 0 && (
        <MaidGallery items={[...teams].sort((x, y) => y.created_at - x.created_at)} start={Math.min(teamAt, teams.length - 1)}   // newest first, as the grid
                     title={t('teamTitle')} labels={{ approve: t('approve'), reject: t('reject') }}
                     onReview={(id, action) => send([id], action)}
                     onClose={() => setTeamAt(null)} />)}
      {/* custom tab: who has which approved / pending pose pictures */}
      {tab === 'shots' && <PoseStatus />}
      {/* tab 3: uniforms + battle suits */}
      {tab === 'outfits' && <OutfitsTab />}
    </div>
  );
}
