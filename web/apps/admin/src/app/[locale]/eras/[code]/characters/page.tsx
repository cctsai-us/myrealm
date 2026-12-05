'use client';
// One era's characters (owner 12-01): 3 tabs — figures (men), maids (fig-maids + regular maids), rifts. Read from
// GET /eras/{code}/data; every edit is PATCH /eras/{code}/nodes/{id} (repo era.json first, then the DB), then read back.
import { useEffect, useState } from 'react';                         // data state
import { useParams, useSearchParams, useRouter } from 'next/navigation';   // [code], ?tab=
import { useLocale, useTranslations } from 'next-intl';              // locale + labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代 › <era> › 角色
import TextField, { type T4 } from '@/components/TextField';         // 4-language field, saves on blur
import CharPics, { PicModal, type Pic, type Group } from '@/components/CharPics';
import { useSortKey, sortOrder, sortTh } from '@/lib/useSort';      // owner 12-04: every table sortable
import HeadThumb from '@/components/HeadThumb';                     // owner 12-01: the list shows the head only   // picture slots + generate + review (07's APIs)

type Opt = { id: string; name: Name };                               // one traits_pool choice
type Pool = Record<string, { look?: Record<string, Opt[]> }>;        // traits_pool: {female|male: {look: {field: [choices]}}}
type Suit = { suit?: boolean; id?: string; inner?: T4 | string };    // normal / battle_suit
type Stats = { strength?: number; intelligence?: number; endurance?: number; stamina?: number };
type Persona = { id?: string; expression?: T4; personality?: { traits?: T4; speech?: T4 } };
type Look = Record<string, T4 | string>;                             // look fields: 4-language (figures) or a pool code (maids, rifts)
type Fig = { id: string; name: T4; role?: T4; gender?: string; persona?: Persona;
  traits?: { look?: { female?: Look; male?: Look }; normal?: Suit; battle_suit?: Suit };
  maid?: { level?: number; stats?: Stats; weapon?: string[]; traits?: { normal?: Suit; battle_suit?: Suit } } };
type Char = { id: string; name: T4; nickname?: T4; gender?: string; level?: number | null; site_id?: string | null;
  event_id?: string | null; stats?: Stats; weapon?: string[]; persona?: Persona;
  traits?: { look?: Look & { female?: Look; male?: Look }; normal?: Suit; battle_suit?: Suit } };   // regular maid / rift
type Page = { id: string; kind: string; figure_ids?: string[] };
type Era = { name: Name; year: number;
  sites: { id: string; name: Name; events: { id: string; title: T4; pages: Page[] }[] }[];
  universe: { figure: Fig[]; maid: { traits_pool: Pool; list: Char[] }; rift: { traits_pool: Pool; list: Char[] }; starter?: { list: Char[] };
              weapon: { id: string; name: Name }[] } };

const TABS = ['figure', 'maid', 'rift', 'starter'] as const;                    // the 3 tabs (owner 12-01)
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;   // stats in template order
type Bulk = { at: number; total: number; sent: number; jobs: Record<string, string[]>; left: Record<string, number>;
  skipped: Record<string, number>; finished?: number };              // one "generate this tab" click and its progress
const ANG = ['front', 'l45', 'r45'];                                 // front + 45° left / right (owner 12-01)
const ANGLES: Group = { key: '', poses: ANG, steps: [['front'], ['l45', 'r45']] };   // front first, then left + right from it
const grp = (key: string, g: Group = ANGLES): Group => ({ ...g, key });   // one outfit group of slots
const WHOLE = (key: string, poses: string[]): Group => ({ key, poses, steps: [poses] });   // one button for the whole group
const FIG_MEN: Group[] = [grp('era')];                               // fig-men: 3 slots
const MAID: Group[] = [grp('era'), grp('battle'), WHOLE('battle_fight', ['l', 'r']),
  WHOLE('battle_won', ANG), WHOLE('battle_lost', ANG)];              // maids: 17 slots (owner 12-01)
const RIFT: Group[] = MAID;                                          // rifts: 14 slots per mask set (no uniform)
type Uni = { code: string; name: string; names?: Name; kind: string; active: boolean };   // a uniform (Outfits tab)
const LOOK = ['age', 'height', 'figure', 'body_type', 'face', 'eye_shape', 'eye_color', 'brows', 'skin', 'hair_length',
  'hair_texture', 'hair_color', 'hair_style', 'mole', 'features', 'accessories', 'signature_color', 'expression'];   // templates/era look keys, in order
const ordered = (l: Look) => Object.entries(l).sort(([a], [b]) => LOOK.indexOf(a) - LOOK.indexOf(b));   // look fields in template order

export default function CharactersPage() {
  const { code } = useParams<{ code: string }>();                    // e.g. honnoji_1582
  const sq = useSearchParams();                                      // ?tab= & ?set=
  const tab = (sq.get('tab') ?? 'figure') as (typeof TABS)[number];  // open tab from the URL
  const setK = Number(sq.get('set') ?? 0) || 0;                      // owner 11-30: regular maids / rifts have X picture sets; 0 = the set list
  const router = useRouter();                                        // switch tabs in the URL
  const t = useTranslations('chars');                                // labels
  const locale = useLocale();                                        // for names
  const [d, setD] = useState<Era | null>(null);                      // the era.json
  const [err, setErr] = useState('');                                // API error
  const [open, setOpen] = useState(sq.get('open') ?? '');           // the expanded row's id (?open= from the renders page)
  const [kind, setKind] = useState<'fig' | 'reg'>(sq.get('kind') === 'reg' ? 'reg' : 'fig');   // maids tab: fig-maids or regular maids (?kind=)
  const [pics, setPics] = useState<Record<string, Pic[]>>({});       // pictures by figure id (newest first)
  const [lv, setLv] = useState(1);                                   // rifts: which mask level is shown
  const [sortS, setSortS] = useSortKey();                            // owner 12-04: the character lists' clicked column
  const [setSort, setSetSort] = useSortKey();                        // owner 12-04: the set list's clicked column
  const [sets, setSets] = useState<Record<string, number> | null>(null);   // setting era_image_sets {default, <era code>}
  useEffect(() => { api<{ value: Record<string, number> }>('/settings/era_image_sets').then((r) => setSets(r.value)).catch((e) => setErr(e.message)); }, []);
  const [big, setBig] = useState<Pic | null>(null);                  // a list thumbnail opened large
  const [unis, setUnis] = useState<Uni[]>([]);                       // owner 12-02: the uniforms to pick from
  useEffect(() => { api<Uni[]>('/outfits').then((r) => setUnis(r.filter((o) => o.kind === 'uniform' && o.active))).catch((e) => setErr(e.message)); }, []);
  const [uni, setUni] = useState<Record<string, string>>({});        // owner 12-02: one uniform per tab (maid / starter)
  const uniOf = (tb: string) => unis.find((o) => o.code === uni[tb]);   // the tab's chosen uniform
  const maidGroups = (tb: string): Group[] => { const o = uniOf(tb);   // + the chosen uniform's 3 slots, first
    return o ? [{ ...grp(`uniform_${o.code}`), title: `${t('grp.uniform')}：${loc(o.names, locale) || o.name}` }, ...MAID] : MAID; };
  const [rowMsg, setRowMsg] = useState<Record<string, string>>({});  // a row's last 產圖 result
  const [bulk, setBulk] = useState<Bulk | null>(null);               // owner 12-01: one click for a whole tab, with its progress
  const store = `mym8.chargen.${code}.${tab}.${tab === 'maid' ? kind : ''}.${setK}`;   // one per tab (and maid kind), kept in this browser
  useEffect(() => { const x = localStorage.getItem(store); setBulk(x ? JSON.parse(x) : null); }, [store]);
  const keep = (b: Bulk | null) => { setBulk(b); if (b) localStorage.setItem(store, JSON.stringify(b)); else localStorage.removeItem(store); };
  useEffect(() => {                                                  // every 15 s: which characters are finished
    if (!bulk || bulk.sent < bulk.total || bulk.finished) return;
    const id = setInterval(async () => {
      const b = { ...bulk, left: { ...bulk.left } };
      for (const [cid, jobs] of Object.entries(b.jobs)) {
        if (!jobs.length || b.left[cid] === 0) continue;             // nothing queued / already done
        try { const st = await api<{ left: number }>('/maids/render/status', { method: 'POST', body: JSON.stringify({ ids: jobs }) }); b.left[cid] = st.left; } catch { /* next round */ }
      }
      if (Object.keys(b.jobs).every((c) => !b.jobs[c].length || b.left[c] === 0)) b.finished = Date.now();
      keep(b); reloadPics();                                         // show the new pictures as they land
    }, 15000);
    return () => clearInterval(id);
  }, [bulk]);
  const loadPics = (ids: string[]) => {                               // owner 12-03: the API takes ≤200 ids per call
    if (!ids.length) return;                                         // nothing to ask
    const parts = Array.from({ length: Math.ceil(ids.length / 200) }, (_, i) => ids.slice(i * 200, i * 200 + 200));   // 200 per call
    Promise.all(parts.map((p) => api<{ figures: Record<string, Pic[]> }>(`/eras/${code}/characters/assets?ids=${p.join(',')}`)))
      .then((rs) => setPics(Object.assign({}, ...rs.map((r) => r.figures))))   // one map for the page
      .catch((e) => setErr(e.message));                              // the API's message
  };
  const ids = (x: Era | null) => x?.universe?.figure ? [...x.universe.figure, ...x.universe.maid.list, ...x.universe.rift.list, ...(x.universe.starter?.list ?? [])].map((c) => c.id) : [];   // every character
  useEffect(() => { loadPics(ids(d)); }, [d]);                       // after the era.json is read
  const load = () => api<Era>(`/eras/${code}/data`).then(setD).catch((e) => setErr(e.message));   // (re)read
  useEffect(() => { load(); }, [code]);                              // once per era
  if (!d) return <div className="p-4">{err || '…'}</div>;            // loading / error
  if (!d.universe?.figure) return <div className="p-4">{t('none')}</div>;   // era.json without characters (not imported yet)
  const save = (id: string, f: object) => api(`/eras/${code}/nodes/${id}`, { method: 'PATCH', body: JSON.stringify(f) })
    .then(() => { setErr(''); load(); }).catch((x) => setErr(x.message));   // one node's fields, then read back
  const u = d.universe;                                              // figures, maids, rifts, weapons
  const starters = u.starter?.list ?? [];                            // owner 12-01: non-event maids (new players draw 5)
  const men = u.figure.filter((f) => !f.maid);                       // figures who are not fig-maids
  const figMaids = u.figure.filter((f) => f.maid);                   // fig-maids
  const events = d.sites.flatMap((s) => s.events.map((e) => ({ ...e, site: s })));   // every Event with its site
  const evName = (id?: string | null) => loc(events.find((e) => e.id === id)?.title, locale) || '—';   // Event title
  const where = (fid: string) => events.map((e) => ({ e, n: e.pages.filter((p) => p.figure_ids?.includes(fid)).length }))   // owner 12-01: event (scenes), linked
    .filter(({ n }) => n > 0).map(({ e, n }) => (
      <a key={e.id} href={`/${locale}/eras/${code}/${e.site.id}/${e.id}`} onClick={(x) => x.stopPropagation()}
         className="mr-2 inline-block whitespace-nowrap text-blue-700 hover:underline">{loc(e.title, locale)} ({n})</a>));
  const weapon = (ids?: string[]) => (ids ?? []).map((w) => loc(u.weapon.find((x) => x.id === w)?.name, locale) || w).join('、');   // weapon names
  const reloadPics = () => loadPics(ids(d));                         // after a review / delete / finished job
  const front = (fid: string, v: string) => {                       // the list's front picture: approved first, else the newest
    const all = (pics[fid] ?? []).filter((x) => x.variant === v); return all.find((x) => x.status === 'approved') ?? all[0];
  };
  const thumb = (fid: string, v: string) => { const p = front(fid, v);   // owner 12-01: larger thumbnail, click = large view
    return p ? <HeadThumb id={p.id} crop="head" size={160} title={p.variant} onClick={(x) => { x.stopPropagation(); setBig(p); }} />   // owner 12-01: head only
      : <span className="text-slate-300">—</span>; };
  const slotNames = (groups: Group[], pre: string) => groups.flatMap((g) => g.poses.map((p) => `${pre}${g.key}_${p}`));   // e.g. s2_battle_won_l45
  const status = (fid: string, names: string[]) => {                 // owner 12-02: status over all her slots + (X/Y)
    const ps = pics[fid] ?? [];                                      // her pictures
    const has = (v: string, s: string) => ps.some((p) => p.variant === v && p.status === s);   // slot v has one in status s
    const x = names.filter((v) => has(v, 'approved')).length;        // approved slots
    const w = x === names.length ? 'approved'                        // every slot approved
      : names.some((v) => has(v, 'pending')) ? 'pending'             // something waits for review
      : 'incomplete';                                                // slots not made / approved yet
    return <span className={`whitespace-nowrap rounded px-1 text-xs text-white ${w === 'approved' ? 'bg-green-700' : w === 'pending' ? 'bg-slate-500' : 'bg-orange-500'}`}>
      {t(`st.${w}`)} ({x}/{names.length})</span>;                    // e.g. 待審 (5/17)
  };
  const riftSlots = (k: number) => [...slotNames(RIFT, `s${k}_nomask_`),   // no mask + Lv.1-5 masks (as the mask buttons)
    ...[1, 2, 3, 4, 5].flatMap((n) => slotNames(RIFT, `s${k}_lv${n}_mask_`))];
  const counts = (fid: string, names: string[]) => {                 // owner 12-04: pictures of these slots: pending / approved / all + last change
    const want = new Set(names); const ps = (pics[fid] ?? []).filter((p) => want.has(p.variant));
    return { pending: ps.filter((p) => p.status === 'pending').length, approved: ps.filter((p) => p.status === 'approved').length, total: ps.length,
             last: ps.reduce((m, p) => Math.max(m, p.created_at, p.reviewed_at ?? 0), 0) };   // newest drawn or reviewed time (ms)
  };
  const rowsOf = <X extends { id: string }>(xs: X[], cells: (x: X, n: number) => React.ReactNode[], names: (x: X) => string[]) => {   // owner 12-04: + counts, sorted
    const rs = xs.map((x, n) => { const ns = names(x); const c = counts(x.id, ns);
      const cs = [...cells(x, n), c.pending, c.approved, c.total, c.last ? new Date(c.last).toLocaleString() : '—'];   // the 4 new columns at the end
      const vs = cs.map((v, i) => i === 1 || i === 2 ? c.approved / (ns.length || 1) : i === cs.length - 1 ? c.last   // picture / status: approved share; time: ms
        : typeof v === 'number' || typeof v === 'string' ? v : '');  // other cells: their text or number
      return { x, cells: cs, vals: vs }; });
    return sortOrder(rs, (r, k) => r.vals[+k], sortS).map((i) => rs[i]);   // in the clicked order
  };
  const genTab = async (ids: string[]) => {                         // every character of this tab: slots ["all"], one by one
    if (!confirm(t('genTabConfirm', { n: ids.length }))) return;
    const b: Bulk = { at: Date.now(), total: ids.length, sent: 0, jobs: {}, left: {}, skipped: {} };
    keep({ ...b });
    for (const id of ids) {
      try {
        const r = await api<{ queued: string[]; skipped: { code: string }[] }>(`/eras/${code}/characters/${id}/render`, { method: 'POST', body: JSON.stringify(setK ? { slots: ['all'], set: setK } : { slots: ['all'] }) });
        b.jobs[id] = r.queued; b.left[id] = r.queued.length;         // this character's jobs
        for (const k of r.skipped ?? []) b.skipped[k.code] = (b.skipped[k.code] ?? 0) + 1;   // need_front / no_api counts
      } catch (e) { setErr((e as Error).message); b.jobs[id] = []; }
      b.sent += 1; keep({ ...b });                                   // progress of the sending
    }
    if (Object.values(b.jobs).every((j) => !j.length)) { b.finished = Date.now(); keep({ ...b }); }   // nothing was queued: done at once
  };
  const prog = (b: Bulk) => {                                        // characters finished, minutes to go
    const ids = Object.keys(b.jobs); const done = ids.filter((c) => !b.jobs[c].length || b.left[c] === 0).length;
    const all = ids.reduce((n, c) => n + b.jobs[c].length, 0); const left = ids.reduce((n, c) => n + (b.left[c] ?? 0), 0);
    const mins = all > left ? Math.ceil(((Date.now() - b.at) / (all - left)) * left / 60000) : null;   // average time per finished job x jobs left
    return { done, mins };
  };
  const X = sets ? (sets[code] ?? sets.default ?? 0) : 0;           // how many sets this era has
  const bySet = (tab === 'maid' && kind === 'reg') || tab === 'rift' || tab === 'starter';   // these tabs work set by set
  const per = tab === 'rift' ? RIFT.reduce((n, g) => n + g.poses.length, 0) * 6 : maidGroups(tab).reduce((n, g) => n + g.poses.length, 0);   // slots per character (rift: no mask + Lv.1-5)
  const setChars = tab === 'rift' ? u.rift.list : tab === 'starter' ? starters : u.maid.list;       // the characters of a set
  const setStats = (k: number) => {                                  // owner 12-01: progress of one set
    const c = { gen: 0, pending: 0, approved: 0, rejected: 0 };
    for (const ch of setChars) {
      const best = new Map<string, string>();                        // slot -> best status (approved > pending > rejected)
      for (const p of pics[ch.id] ?? []) if (p.variant.startsWith(`s${k}_`)) {
        const o = best.get(p.variant); if (!o || p.status === 'approved' || (p.status === 'pending' && o === 'rejected')) best.set(p.variant, p.status);
      }
      c.gen += best.size; for (const st of best.values()) c[st as 'pending' | 'approved' | 'rejected'] += 1;
    }
    return { ...c, total: setChars.length * per };
  };
  const openSet = (k: number) => router.replace(`?tab=${tab}${tab === 'maid' ? '&kind=reg' : ''}&set=${k}`);   // a set's list of all maids / rifts
  const tabIds = tab === 'figure' ? men.map((f) => f.id) : tab === 'maid' ? (kind === 'fig' ? figMaids.map((f) => f.id) : u.maid.list.map((m) => m.id)) : tab === 'starter' ? starters.map((m) => m.id) : u.rift.list.map((r) => r.id);   // what this tab shows
  const hasPics = (id: string) => (pics[id] ?? []).some((p) => !setK || p.variant.startsWith(`s${setK}_`));   // pictures of this set (or any, for figures)
  const restIds = tabIds.filter((id) => !hasPics(id));               // owner 12-01: 「產其餘」 = characters of this list without a picture yet
  const genOne = (id: string) => api<{ queued: string[]; skipped: { code: string; message: string }[] }>(`/eras/${code}/characters/${id}/render`,
    { method: 'POST', body: JSON.stringify(setK ? { slots: ['all'], set: setK } : { slots: ['all'] }) })   // owner 12-01: one row's button
    .then((r) => setRowMsg((m) => ({ ...m, [id]: r.queued.length ? t('rowQueued', { n: r.queued.length }) : [...new Set(r.skipped.map((x) => x.message))].join('；') })))
    .catch((e) => setRowMsg((m) => ({ ...m, [id]: e.message })));
  const reviewBig = (p: Pic, ok: boolean) => {                      // approve / reject from the large view
    const note = ok ? '' : prompt(t('rejectWhy')) ?? '';
    if (!ok && !note.trim()) return;                                 // a reason is needed to reject
    api(`/assets/${p.id}/${ok ? 'approve' : 'reject'}`, { method: 'POST', body: JSON.stringify({ note }) }).then(() => { setBig(null); reloadPics(); }).catch((e) => setErr(e.message));
  };
  const count = { figure: men.length, maid: figMaids.length + u.maid.list.length, rift: u.rift.list.length, starter: starters.length };   // tab counts
  const tabOf = { figure: men.map((f) => f.id), maid: [...figMaids.map((f) => f.id), ...u.maid.list.map((m) => m.id)],   // each tab's character ids
                  rift: u.rift.list.map((r) => r.id), starter: starters.map((m) => m.id) };
  const review = Object.fromEntries(TABS.map((k) => [k, tabOf[k].reduce((n, id) => n + (pics[id] ?? []).filter((p) => p.status === 'pending').length, 0)]));   // owner 12-02: pictures waiting for review per tab

  const Head = ({ cols }: { cols: string[] }) => (                  // owner 12-01: a header row on every list
    <thead><tr className="border-b text-left text-slate-600">{[...cols, 'st.pending', 'st.approved', 'hTotal', 'hUpdated'].map((c, i) => sortTh(sortS, setSortS, String(i), c === '#' ? '#' : t(c)))}<th className="p-2 font-medium">{t('hGen')}</th></tr></thead>
  );
  const Row = ({ id, cells, children }: { id: string; cells: React.ReactNode[]; children: React.ReactNode }) => (
    <>
      {/* a click opens the editor row below */}
      <tr className="cursor-pointer border-t hover:bg-slate-50" onClick={() => setOpen(open === id ? '' : id)}>
        {cells.map((c, i) => <td key={i} className={`p-2 align-top ${i === 0 ? 'text-slate-500' : i === 3 ? 'whitespace-nowrap font-medium' : ''}`}>{c}</td>)}
        <td className="p-2 align-top">                                {/* owner 12-01: generate this one character */}
          <button onClick={(x) => { x.stopPropagation(); genOne(id); }} className="whitespace-nowrap rounded bg-slate-800 px-2 py-0.5 text-xs text-white">{t('genRow')}</button>
          {rowMsg[id] && <div className="mt-1 max-w-40 text-xs text-amber-700">{rowMsg[id]}</div>}
        </td>
      </tr>
      {open === id && <tr><td colSpan={cells.length + 1} className="bg-slate-50 p-3">{children}</td></tr>}
    </>
  );
  const LookCodes = ({ look, pool, onSave }: { look: Look; pool?: Record<string, Opt[]>; onSave: (l: Look) => void }) => (
    <div className="grid gap-2 md:grid-cols-3">{ordered(look).map(([k, v]) => (   /* one field per template key */
      <label key={k} className="text-sm">{t(`look.${k}`)}
        {pool?.[k]?.length                                             /* choices from traits_pool, else free text */
          ? <select value={String(v)} onChange={(x) => onSave({ ...look, [k]: x.target.value })}
                    className="mt-1 block w-full rounded border px-2 py-1">
              {pool[k].map((o) => <option key={o.id} value={o.id}>{loc(o.name, locale) || o.id}</option>)}
            </select>
          : <input defaultValue={String(v)} onBlur={(x) => x.target.value !== v && onSave({ ...look, [k]: x.target.value })}
                   className="mt-1 block w-full rounded border px-2 py-1" />}       {/* no pool for this key: free text */}
      </label>))}
    </div>
  );
  const LookText = ({ look, onSave }: { look: Look; onSave: (l: Look) => void }) => (
    <div className="grid gap-3 md:grid-cols-2">{ordered(look).map(([k, v]) => (   /* 4-language look (figures) */
      <TextField key={k} label={t(`look.${k}`)} value={v as T4} onSave={(n) => onSave({ ...look, [k]: n })} />))}
    </div>
  );
  const StatsBox = ({ s, onSave }: { s?: Stats; onSave: (s: Stats) => void }) => (
    <div className="flex flex-wrap gap-3">{STATS.map((k) => (
      <label key={k} className="text-sm">{t(`stats.${k}`)}
        <input type="number" min={0} defaultValue={s?.[k] ?? ''} className="ml-2 w-20 rounded border px-2 py-1"
               onBlur={(x) => Number(x.target.value) !== s?.[k] && onSave({ ...s, [k]: Number(x.target.value) })} />
      </label>))}
    </div>
  );
  const WeaponBox = ({ ids, onSave }: { ids?: string[]; onSave: (w: string[]) => void }) => (
    <label className="text-sm">{t('weapon')}
      <select value={ids?.[0] ?? ''} onChange={(x) => onSave([x.target.value])} className="ml-2 rounded border px-2 py-1">
        {u.weapon.map((w) => <option key={w.id} value={w.id}>{loc(w.name, locale)}</option>)}
      </select>
    </label>
  );
  const PersonaBox = ({ p, onSave }: { p?: Persona; onSave: (p: Persona) => void }) => (
    <div className="grid gap-3 md:grid-cols-3">
      <TextField label={t('expression')} value={p?.expression} onSave={(v) => onSave({ ...p, expression: v })} />
      <TextField label={t('personality')} value={p?.personality?.traits} area
                 onSave={(v) => onSave({ ...p, personality: { ...p?.personality, traits: v } })} />
      <TextField label={t('speech')} value={p?.personality?.speech}
                 onSave={(v) => onSave({ ...p, personality: { ...p?.personality, speech: v } })} />
    </div>
  );
  const suitText = (s?: Suit) => (s?.suit ? `${t('suit')}：${s.id}` : '');   // a suit by id, shown only

  return (
    <div className="space-y-3 p-4">
      <Breadcrumbs extra={[{ label: `${loc(d.name, locale)}（${d.year}）`, href: `/eras/${code}` },
                           { label: t('title') }]} />
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <a href={`/${locale}/renders?era=${code}`} className="inline-block rounded border px-3 py-1 text-sm text-blue-700 hover:bg-slate-50">{t('recentLink')}</a>   {/* owner 12-01: 最近產圖 */}
      <div className="flex gap-2">{TABS.map((k) => (                /* 人物 / 女僕 / Rift */
        <button key={k} onClick={() => { setOpen(''); router.replace(`?tab=${k}`); }}
                className={`rounded px-3 py-1 ${tab === k ? 'bg-slate-800 text-white' : 'border'}`}>{t(`tab.${k}`)} {count[k]} ({review[k]})</button>))}
      </div>

      {tab === 'maid' && <div className="flex gap-2 text-sm">{(['fig', 'reg'] as const).map((k) => (   /* fig-maids / regular maids, right under the 女僕 tab */
        <button key={k} onClick={() => { setKind(k); setOpen(''); router.replace(`?tab=maid&kind=${k}`); }}
                className={`rounded px-2 py-0.5 ${kind === k ? 'bg-slate-600 text-white' : 'border'}`}>
          {t(`maidKind.${k}`)} {k === 'fig' ? figMaids.length : u.maid.list.length}</button>))}
      </div>}
      {(tab === 'maid' || tab === 'starter') && <label className="flex items-center gap-2 text-sm">{t('grp.uniform')}   {/* owner 12-02: one per tab */}
        <select value={uni[tab] ?? ''} onChange={(x) => setUni((m) => ({ ...m, [tab]: x.target.value }))} className="rounded border px-2 py-1">
          <option value="">—</option>{unis.map((o) => <option key={o.code} value={o.code}>{loc(o.names, locale) || o.name}</option>)}</select></label>}
      {bySet && !setK && <section className="space-y-2">           {/* owner 12-01: the list of picture sets, with progress */}
        <table className="w-fit bg-white text-sm">
          <thead><tr className="border-b text-left text-slate-600">{['set', 'hChars', 'hGen', 'st.pending', 'st.approved', 'st.rejected', 'hDone'].map((h, i) => sortTh(setSort, setSetSort, String(i), t(h)))}<th className="p-2" /></tr></thead>
          <tbody>{(() => { const ks = Array.from({ length: X }, (_, i) => i + 1); const st = ks.map(setStats);   // owner 12-04: sortable too
            return sortOrder(ks, (k, c) => { const x = st[k - 1]; return [k, setChars.length, x.gen, x.pending, x.approved, x.rejected, x.approved / (x.total || 1)][+c]; }, setSort).map((i) => ks[i]); })().map((k) => { const c = setStats(k); const run = typeof window !== 'undefined' && localStorage.getItem(`mym8.chargen.${code}.${tab}.${tab === 'maid' ? kind : ''}.${k}`); const b = run ? JSON.parse(run) as Bulk : null; return (
            <tr key={k} className="border-b">
              <td className="p-2 font-medium">{t('setN', { k })}</td><td className="p-2">{setChars.length}</td>
              <td className="p-2">{c.gen}／{c.total}</td><td className="p-2">{c.pending}</td><td className="p-2 text-green-700">{c.approved}</td><td className="p-2 text-orange-600">{c.rejected}</td>
              <td className="p-2"><div className="h-2 w-32 overflow-hidden rounded bg-slate-200"><div className="h-full bg-green-600" style={{ width: `${(c.approved / (c.total || 1)) * 100}%` }} /></div>
                <span className="text-xs text-slate-500">{Math.floor((c.approved / (c.total || 1)) * 100)}%{b && !b.finished ? `・${t('genTabProgress', { done: prog(b).done, total: b.total })}` : ''}</span></td>
              <td className="p-2"><button onClick={() => openSet(k)} className="rounded bg-slate-800 px-3 py-1 text-white">{t('openSet')}</button></td>
            </tr>); })}
          </tbody>
        </table>
        {/* owner 12-04: one pool, set 1 only — no 加一組 */}
      </section>}
      {bySet && !!setK && <div className="flex items-center gap-3 text-sm">
        <button onClick={() => router.replace(`?tab=${tab}${tab === 'maid' ? '&kind=reg' : ''}`)} className="text-blue-700 hover:underline">← {t('allSets')}</button>
        <span className="font-semibold">{t('setN', { k: setK })}</span>
      </div>}
      {(!bySet || !!setK) && <div className="flex items-center gap-3 text-sm">            {/* owner 12-01: start generating a whole tab with one click */}
        <button onClick={() => genTab(restIds)} disabled={(!!bulk && !bulk.finished) || !restIds.length}
                className="rounded bg-slate-800 px-3 py-1 text-white disabled:bg-slate-300">{t('genRest', { n: restIds.length })}</button>
        {bulk && (() => { const p = prog(bulk); return (
          <span className="text-slate-600">
            {bulk.sent < bulk.total ? t('genTabSending', { sent: bulk.sent, total: bulk.total })
              : Object.values(bulk.jobs).every((j) => !j.length) ? t('genTabNone')   // nothing queued (e.g. no API for this kind yet)
              : bulk.finished ? t('genTabDone', { total: bulk.total })
              : t('genTabProgress', { done: p.done, total: bulk.total }) + (p.mins === null ? t('etaWait') : t('eta', { m: p.mins }))}
            {Object.entries(bulk.skipped).map(([k, n]) => <span key={k} className="ml-2 text-amber-700">{t(`skip.${k}`)} {n}</span>)}
            {bulk.finished && <button onClick={() => keep(null)} className="ml-2 underline">{t('clear')}</button>}
          </span>); })()}
      </div>}

      {big && <PicModal pic={big} onClose={() => setBig(null)} onReview={reviewBig} />}
      {tab === 'figure' && <table className="w-full max-w-6xl bg-white text-sm"><Head cols={['#', 'hPic', 'hStatus', 'name', 'role', 'hWhere']} /><tbody>
        {rowsOf(men, (f, n) => [n + 1, thumb(f.id, 'era_front'), status(f.id, slotNames(FIG_MEN, '')), loc(f.name, locale), loc(f.role, locale), (where(f.id).length ? where(f.id) : '—')], () => slotNames(FIG_MEN, '')).map(({ x: f, cells }) => (
          <Row key={f.id} id={f.id} cells={cells}>
            <div className="space-y-3">
              <CharPics code={code} charId={f.id} prefix="" groups={FIG_MEN} pics={pics[f.id] ?? []} reload={reloadPics} all />
              <div className="grid gap-3 md:grid-cols-2">
                <TextField label={t('name')} value={f.name} onSave={(v) => save(f.id, { name: v })} />
                <TextField label={t('role')} value={f.role} area onSave={(v) => save(f.id, { role: v })} />
              </div>
              <LookText look={f.traits?.look?.male ?? {}} onSave={(l) => save(f.id, { traits: { look: { ...f.traits?.look, male: l } } })} />
              <TextField label={t('normal')} value={f.traits?.normal?.inner as T4} area
                         onSave={(v) => save(f.id, { traits: { normal: { suit: false, inner: v } } })} />
              <PersonaBox p={f.persona} onSave={(p) => save(f.id, { persona: p })} />
            </div>
          </Row>))}
      </tbody></table>}

      {tab === 'maid' && <>
        {(kind === 'fig' || !!setK) && <table className="w-full max-w-6xl bg-white text-sm">
          <Head cols={kind === 'fig' ? ['#', 'hPic', 'hStatus', 'name', 'level', 'weapon', 'hWhere'] : ['#', 'hPic', 'hStatus', 'name', 'nickname', 'level', 'weapon']} />
          <tbody>
          {kind === 'fig' && rowsOf(figMaids, (f, n) => [n + 1, thumb(f.id, 'era_front'), status(f.id, slotNames(maidGroups('maid'), '')), loc(f.name, locale), `Lv.${f.maid?.level ?? '—'}`, weapon(f.maid?.weapon), (where(f.id).length ? where(f.id) : '—')], () => slotNames(maidGroups('maid'), '')).map(({ x: f, cells }) => (
            <Row key={f.id} id={f.id} cells={cells}>
              <div className="space-y-3">
                <CharPics code={code} charId={f.id} prefix="" groups={maidGroups('maid')} pics={pics[f.id] ?? []} reload={reloadPics} all />
                <TextField label={t('name')} value={f.name} onSave={(v) => save(f.id, { name: v })} />
                <LookText look={f.traits?.look?.female ?? {}} onSave={(l) => save(f.id, { traits: { look: { ...f.traits?.look, female: l } } })} />
                <TextField label={t('normal')} value={f.maid?.traits?.normal?.inner as T4} area
                           onSave={(v) => save(f.id, { maid: { traits: { normal: { suit: false, inner: v } } } })} />
                <div className="text-sm text-slate-600">{t('battleSuit')}：{suitText(f.maid?.traits?.battle_suit)}</div>
                <StatsBox s={f.maid?.stats} onSave={(s) => save(f.id, { maid: { stats: s } })} />
                <WeaponBox ids={f.maid?.weapon} onSave={(w) => save(f.id, { maid: { weapon: w } })} />
                <PersonaBox p={f.persona} onSave={(p) => save(f.id, { persona: p })} />
              </div>
            </Row>))}
          {kind === 'reg' && !!setK && rowsOf(u.maid.list, (m, n) => [n + 1, thumb(m.id, `s${setK}_era_front`), status(m.id, slotNames(maidGroups('maid'), `s${setK}_`)), loc(m.name, locale), loc(m.nickname, locale) || '—', `Lv.${m.level ?? '—'}`, weapon(m.weapon)], () => slotNames(maidGroups('maid'), `s${setK}_`)).map(({ x: m, cells }) => (
            <Row key={m.id} id={m.id} cells={cells}>
              <div className="space-y-3">
                <CharPics code={code} charId={m.id} prefix="" set={setK} groups={maidGroups('maid')} pics={pics[m.id] ?? []} reload={reloadPics} all />
                <div className="grid gap-3 md:grid-cols-2">
                  <TextField label={t('name')} value={m.name} onSave={(v) => save(m.id, { name: v })} />
                  <TextField label={t('nickname')} value={m.nickname} onSave={(v) => save(m.id, { nickname: v })} />
                </div>
                <LookCodes look={(m.traits?.look ?? {}) as Look} pool={u.maid.traits_pool.female?.look}
                           onSave={(l) => save(m.id, { traits: { ...m.traits, look: l } })} />
                <div className="text-sm text-slate-600">{t('normal')}：{suitText(m.traits?.normal)}　{t('battleSuit')}：{suitText(m.traits?.battle_suit)}</div>
                <StatsBox s={m.stats} onSave={(s) => save(m.id, { stats: s })} />
                <WeaponBox ids={m.weapon} onSave={(w) => save(m.id, { weapon: w })} />
                <PersonaBox p={m.persona} onSave={(p) => save(m.id, { persona: p })} />
              </div>
            </Row>))}
        </tbody></table>}
      </>}

      {/* owner 12-01: non-event maids, same editor as regular maids */}
      {tab === 'starter' && !!setK && <table className="w-full max-w-6xl bg-white text-sm">
        <Head cols={['#', 'hPic', 'hStatus', 'name', 'nickname', 'level', 'weapon']} />
        <tbody>{rowsOf(starters, (m, n) => [n + 1, thumb(m.id, `s${setK}_era_front`), status(m.id, slotNames(maidGroups('starter'), `s${setK}_`)), loc(m.name, locale), loc(m.nickname, locale) || '—', `Lv.${m.level ?? '—'}`, weapon(m.weapon)], () => slotNames(maidGroups('starter'), `s${setK}_`)).map(({ x: m, cells }) => (
          <Row key={m.id} id={m.id} cells={cells}>
            <div className="space-y-3">
              <CharPics code={code} charId={m.id} prefix="" set={setK} groups={maidGroups('starter')} pics={pics[m.id] ?? []} reload={reloadPics} all />
              <div className="grid gap-3 md:grid-cols-2">
                <TextField label={t('name')} value={m.name} onSave={(v) => save(m.id, { name: v })} />
                <TextField label={t('nickname')} value={m.nickname} onSave={(v) => save(m.id, { nickname: v })} />
              </div>
              <LookCodes look={(m.traits?.look ?? {}) as Look} pool={u.maid.traits_pool.female?.look}
                         onSave={(l) => save(m.id, { traits: { ...m.traits, look: l } })} />
              <div className="text-sm text-slate-600">{t('normal')}：{suitText(m.traits?.normal)}　{t('battleSuit')}：{suitText(m.traits?.battle_suit)}</div>
              <StatsBox s={m.stats} onSave={(s) => save(m.id, { stats: s })} />
              <WeaponBox ids={m.weapon} onSave={(w) => save(m.id, { weapon: w })} />
              <PersonaBox p={m.persona} onSave={(p) => save(m.id, { persona: p })} />
            </div>
          </Row>))}
        </tbody></table>}

      {tab === 'rift' && !!setK && <table className="w-full max-w-6xl bg-white text-sm"><Head cols={['#', 'hPic', 'hStatus', 'name', 'nickname', 'hEvent', 'level', 'weapon']} /><tbody>
        {rowsOf(u.rift.list, (r, n) => [n + 1, thumb(r.id, `s${setK}_nomask_era_front`), status(r.id, riftSlots(setK)), loc(r.name, locale), loc(r.nickname, locale) || '—', evName(r.event_id), `Lv.${r.level ?? '—'}`, weapon(r.weapon)], () => riftSlots(setK)).map(({ x: r, cells }) => {
          const g = (r.gender === 'female' ? 'female' : 'male');          // look block by gender
          return (
            <Row key={r.id} id={r.id} cells={cells}>
              <div className="space-y-3">
                <div className="text-sm font-semibold">{t('nomask')}</div>
                <CharPics code={code} charId={r.id} prefix="nomask_" set={setK} groups={RIFT} pics={pics[r.id] ?? []} reload={reloadPics} all />
                <div className="flex items-center gap-1 text-sm font-semibold">{t('mask')}
                  {[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setLv(n)}
                    className={`rounded px-2 py-0.5 text-xs ${lv === n ? 'bg-slate-600 text-white' : 'border'}`}>Lv.{n}</button>)}
                </div>
                <CharPics code={code} charId={r.id} prefix={`lv${lv}_mask_`} set={setK} groups={RIFT} pics={pics[r.id] ?? []} reload={reloadPics} />
                <div className="grid gap-3 md:grid-cols-2">
                  <TextField label={t('name')} value={r.name} onSave={(v) => save(r.id, { name: v })} />
                  <TextField label={t('nickname')} value={r.nickname} onSave={(v) => save(r.id, { nickname: v })} />
                </div>
                <label className="text-sm">{t('level')}
                  <select value={r.level ?? ''} onChange={(x) => save(r.id, { level: Number(x.target.value) })} className="ml-2 rounded border px-2 py-1">
                    {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>Lv.{n}</option>)}
                  </select>
                </label>
                <LookCodes look={(r.traits?.look?.[g] ?? {}) as Look} pool={u.rift.traits_pool[g]?.look}
                           onSave={(l) => save(r.id, { traits: { ...r.traits, look: { ...r.traits?.look, [g]: l } } })} />
                <StatsBox s={r.stats} onSave={(s) => save(r.id, { stats: s })} />
                <WeaponBox ids={r.weapon} onSave={(w) => save(r.id, { weapon: w })} />
                <PersonaBox p={r.persona} onSave={(p) => save(r.id, { persona: p })} />
              </div>
            </Row>);
        })}
      </tbody></table>}
    </div>
  );
}
