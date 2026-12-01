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
import CharPics, { PicModal, type Pic, type Group } from '@/components/CharPics';   // picture slots + generate + review (07's APIs)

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
  universe: { figure: Fig[]; maid: { traits_pool: Pool; list: Char[] }; rift: { traits_pool: Pool; list: Char[] };
              weapon: { id: string; name: Name }[] } };

const TABS = ['figure', 'maid', 'rift'] as const;                    // the 3 tabs (owner 12-01)
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;   // stats in template order
type Bulk = { at: number; total: number; sent: number; jobs: Record<string, string[]>; left: Record<string, number>;
  skipped: Record<string, number>; finished?: number };              // one "generate this tab" click and its progress
const ANG = ['front', 'l45', 'r45'];                                 // front + 45° left / right (owner 12-01)
const ANGLES: Group = { key: '', poses: ANG, steps: [['front'], ['l45', 'r45']] };   // front first, then left + right from it
const grp = (key: string, g: Group = ANGLES): Group => ({ ...g, key });   // one outfit group of slots
const WHOLE = (key: string, poses: string[]): Group => ({ key, poses, steps: [poses] });   // one button for the whole group
const FIG_MEN: Group[] = [grp('era')];                               // fig-men: 3 slots
const MAID: Group[] = [grp('uniform'), grp('era'), grp('battle'), WHOLE('battle_fight', ['l', 'r']),
  WHOLE('battle_won', ANG), WHOLE('battle_lost', ANG)];              // maids: 17 slots (owner 12-01)
const RIFT: Group[] = MAID.filter((g) => g.key !== 'uniform');       // rifts: 14 slots per mask set
const LOOK = ['age', 'height', 'figure', 'body_type', 'face', 'eye_shape', 'eye_color', 'brows', 'skin', 'hair_length',
  'hair_texture', 'hair_color', 'hair_style', 'mole', 'features', 'accessories', 'signature_color', 'expression'];   // templates/era look keys, in order
const ordered = (l: Look) => Object.entries(l).sort(([a], [b]) => LOOK.indexOf(a) - LOOK.indexOf(b));   // look fields in template order

export default function CharactersPage() {
  const { code } = useParams<{ code: string }>();                    // e.g. honnoji_1582
  const tab = (useSearchParams().get('tab') ?? 'figure') as (typeof TABS)[number];   // open tab from the URL
  const router = useRouter();                                        // switch tabs in the URL
  const t = useTranslations('chars');                                // labels
  const locale = useLocale();                                        // for names
  const [d, setD] = useState<Era | null>(null);                      // the era.json
  const [err, setErr] = useState('');                                // API error
  const [open, setOpen] = useState('');                              // the expanded row's id
  const [kind, setKind] = useState<'fig' | 'reg'>('fig');            // maids tab: fig-maids or regular maids
  const [pics, setPics] = useState<Record<string, Pic[]>>({});       // pictures by figure id (newest first)
  const [lv, setLv] = useState(1);                                   // rifts: which mask level is shown
  const [big, setBig] = useState<Pic | null>(null);                  // a list thumbnail opened large
  const [bulk, setBulk] = useState<Bulk | null>(null);               // owner 12-01: one click for a whole tab, with its progress
  const store = `mym8.chargen.${code}`;                              // kept in this browser: a refresh shows it again
  useEffect(() => { const x = localStorage.getItem(store); if (x) setBulk(JSON.parse(x)); }, [store]);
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
  const loadPics = (ids: string[]) => { if (ids.length) api<{ figures: Record<string, Pic[]> }>(
    `/eras/${code}/characters/assets?ids=${ids.join(',')}`).then((r) => setPics(r.figures)).catch((e) => setErr(e.message)); };   // one call for all
  const ids = (x: Era | null) => x?.universe?.figure ? [...x.universe.figure, ...x.universe.maid.list, ...x.universe.rift.list].map((c) => c.id) : [];   // every character
  useEffect(() => { loadPics(ids(d)); }, [d]);                       // after the era.json is read
  const load = () => api<Era>(`/eras/${code}/data`).then(setD).catch((e) => setErr(e.message));   // (re)read
  useEffect(() => { load(); }, [code]);                              // once per era
  if (!d) return <div className="p-4">{err || '…'}</div>;            // loading / error
  if (!d.universe?.figure) return <div className="p-4">{t('none')}</div>;   // era.json without characters (not imported yet)
  const save = (id: string, f: object) => api(`/eras/${code}/nodes/${id}`, { method: 'PATCH', body: JSON.stringify(f) })
    .then(() => { setErr(''); load(); }).catch((x) => setErr(x.message));   // one node's fields, then read back
  const u = d.universe;                                              // figures, maids, rifts, weapons
  const men = u.figure.filter((f) => !f.maid);                       // figures who are not fig-maids
  const figMaids = u.figure.filter((f) => f.maid);                   // fig-maids
  const events = d.sites.flatMap((s) => s.events.map((e) => ({ ...e, site: s })));   // every Event with its site
  const evName = (id?: string | null) => loc(events.find((e) => e.id === id)?.title, locale) || '—';   // Event title
  const where = (fid: string) => events.flatMap((e) => e.pages.map((p, i) => ({ e, p, i }))   // pages showing this figure
    .filter(({ p }) => p.figure_ids?.includes(fid))).map(({ e, i }) => `${loc(e.title, locale)} ${t('page', { n: i + 1 })}`);
  const weapon = (ids?: string[]) => (ids ?? []).map((w) => loc(u.weapon.find((x) => x.id === w)?.name, locale) || w).join('、');   // weapon names
  const reloadPics = () => loadPics(ids(d));                         // after a review / delete / finished job
  const front = (fid: string, v: string) => {                       // the list's front picture: approved first, else the newest
    const all = (pics[fid] ?? []).filter((x) => x.variant === v); return all.find((x) => x.status === 'approved') ?? all[0];
  };
  const thumb = (fid: string, v: string) => { const p = front(fid, v);   // owner 12-01: larger thumbnail, click = large view
    return p ? <img src={p.url} alt="" onClick={(x) => { x.stopPropagation(); setBig(p); }} className="h-40 w-24 cursor-zoom-in object-contain" />
      : <span className="text-slate-300">—</span>; };
  const status = (fid: string, v: string) => { const p = front(fid, v);   // its status, in its own column
    return p ? <span className={`rounded px-1 text-xs text-white ${p.status === 'approved' ? 'bg-green-700' : p.status === 'rejected' ? 'bg-orange-500' : 'bg-slate-500'}`}>{t(`st.${p.status}`)}</span>
      : <span className="text-slate-300">—</span>; };
  const genTab = async (ids: string[]) => {                         // every character of this tab: slots ["all"], one by one
    if (!confirm(t('genTabConfirm', { n: ids.length }))) return;
    const b: Bulk = { at: Date.now(), total: ids.length, sent: 0, jobs: {}, left: {}, skipped: {} };
    keep({ ...b });
    for (const id of ids) {
      try {
        const r = await api<{ queued: string[]; skipped: { code: string }[] }>(`/eras/${code}/characters/${id}/render`, { method: 'POST', body: JSON.stringify({ slots: ['all'] }) });
        b.jobs[id] = r.queued; b.left[id] = r.queued.length;         // this character's jobs
        for (const k of r.skipped ?? []) b.skipped[k.code] = (b.skipped[k.code] ?? 0) + 1;   // need_front / no_api counts
      } catch (e) { setErr((e as Error).message); b.jobs[id] = []; }
      b.sent += 1; keep({ ...b });                                   // progress of the sending
    }
  };
  const prog = (b: Bulk) => {                                        // characters finished, minutes to go
    const ids = Object.keys(b.jobs); const done = ids.filter((c) => !b.jobs[c].length || b.left[c] === 0).length;
    const all = ids.reduce((n, c) => n + b.jobs[c].length, 0); const left = ids.reduce((n, c) => n + (b.left[c] ?? 0), 0);
    const mins = all > left ? Math.ceil(((Date.now() - b.at) / (all - left)) * left / 60000) : null;   // average time per finished job x jobs left
    return { done, mins };
  };
  const tabIds = tab === 'figure' ? men.map((f) => f.id) : tab === 'maid' ? (kind === 'fig' ? figMaids.map((f) => f.id) : u.maid.list.map((m) => m.id)) : u.rift.list.map((r) => r.id);   // what this tab shows
  const reviewBig = (p: Pic, ok: boolean) => {                      // approve / reject from the large view
    const note = ok ? '' : prompt(t('rejectWhy')) ?? '';
    if (!ok && !note.trim()) return;                                 // a reason is needed to reject
    api(`/assets/${p.id}/${ok ? 'approve' : 'reject'}`, { method: 'POST', body: JSON.stringify({ note }) }).then(() => { setBig(null); reloadPics(); }).catch((e) => setErr(e.message));
  };
  const count = { figure: men.length, maid: figMaids.length + u.maid.list.length, rift: u.rift.list.length };   // tab counts

  const Head = ({ cols }: { cols: string[] }) => (                  // owner 12-01: a header row on every list
    <thead><tr className="border-b text-left text-slate-600">{cols.map((c) => <th key={c} className="p-2 font-medium">{c === '#' ? '#' : t(c)}</th>)}</tr></thead>
  );
  const Row = ({ id, cells, children }: { id: string; cells: React.ReactNode[]; children: React.ReactNode }) => (
    <>
      {/* a click opens the editor row below */}
      <tr className="cursor-pointer border-t hover:bg-slate-50" onClick={() => setOpen(open === id ? '' : id)}>
        {cells.map((c, i) => <td key={i} className={`p-2 align-top ${i === 0 ? 'text-slate-500' : i === 3 ? 'whitespace-nowrap font-medium' : ''}`}>{c}</td>)}
      </tr>
      {open === id && <tr><td colSpan={cells.length} className="bg-slate-50 p-3">{children}</td></tr>}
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
      <Breadcrumbs items={[{ label: t('eras'), href: '/eras' }, { label: `${loc(d.name, locale)}（${d.year}）`, href: `/eras/${code}` },
                           { label: t('title') }]} />
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <div className="flex gap-2">{TABS.map((k) => (                /* 人物 / 女僕 / Rift */
        <button key={k} onClick={() => { setOpen(''); router.replace(`?tab=${k}`); }}
                className={`rounded px-3 py-1 ${tab === k ? 'bg-slate-800 text-white' : 'border'}`}>{t(`tab.${k}`)} {count[k]}</button>))}
      </div>

      <div className="flex items-center gap-3 text-sm">            {/* owner 12-01: start generating a whole tab with one click */}
        <button onClick={() => genTab(tabIds)} disabled={!!bulk && !bulk.finished}
                className="rounded bg-slate-800 px-3 py-1 text-white disabled:bg-slate-300">{t('genTab', { n: tabIds.length })}</button>
        {bulk && (() => { const p = prog(bulk); return (
          <span className="text-slate-600">
            {bulk.sent < bulk.total ? t('genTabSending', { sent: bulk.sent, total: bulk.total })
              : bulk.finished ? t('genTabDone', { total: bulk.total })
              : t('genTabProgress', { done: p.done, total: bulk.total }) + (p.mins === null ? t('etaWait') : t('eta', { m: p.mins }))}
            {Object.entries(bulk.skipped).map(([k, n]) => <span key={k} className="ml-2 text-amber-700">{t(`skip.${k}`)} {n}</span>)}
            {bulk.finished && <button onClick={() => keep(null)} className="ml-2 underline">{t('clear')}</button>}
          </span>); })()}
      </div>

      {big && <PicModal pic={big} onClose={() => setBig(null)} onReview={reviewBig} />}
      {tab === 'figure' && <table className="w-full max-w-6xl bg-white text-sm"><Head cols={['#', 'hPic', 'hStatus', 'name', 'role', 'hWhere']} /><tbody>
        {men.map((f, n) => (
          <Row key={f.id} id={f.id} cells={[n + 1, thumb(f.id, 'era_front'), status(f.id, 'era_front'), loc(f.name, locale), loc(f.role, locale), where(f.id).join('、') || '—']}>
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
        <div className="flex gap-2 text-sm">{(['fig', 'reg'] as const).map((k) => (   /* fig-maids / regular maids */
          <button key={k} onClick={() => { setKind(k); setOpen(''); }}
                  className={`rounded px-2 py-0.5 ${kind === k ? 'bg-slate-600 text-white' : 'border'}`}>
            {t(`maidKind.${k}`)} {k === 'fig' ? figMaids.length : u.maid.list.length}</button>))}
        </div>
        <table className="w-full max-w-6xl bg-white text-sm">
          <Head cols={kind === 'fig' ? ['#', 'hPic', 'hStatus', 'name', 'level', 'weapon', 'hWhere'] : ['#', 'hPic', 'hStatus', 'name', 'nickname', 'level', 'weapon']} />
          <tbody>
          {kind === 'fig' && figMaids.map((f, n) => (
            <Row key={f.id} id={f.id} cells={[n + 1, thumb(f.id, 'era_front'), status(f.id, 'era_front'), loc(f.name, locale), `Lv.${f.maid?.level ?? '—'}`, weapon(f.maid?.weapon), where(f.id).join('、') || '—']}>
              <div className="space-y-3">
                <CharPics code={code} charId={f.id} prefix="" groups={MAID} pics={pics[f.id] ?? []} reload={reloadPics} all />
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
          {kind === 'reg' && u.maid.list.map((m, n) => (
            <Row key={m.id} id={m.id} cells={[n + 1, thumb(m.id, 'era_front'), status(m.id, 'era_front'), loc(m.name, locale), loc(m.nickname, locale) || '—', `Lv.${m.level ?? '—'}`, weapon(m.weapon)]}>
              <div className="space-y-3">
                <CharPics code={code} charId={m.id} prefix="" groups={MAID} pics={pics[m.id] ?? []} reload={reloadPics} all />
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
        </tbody></table>
      </>}

      {tab === 'rift' && <table className="w-full max-w-6xl bg-white text-sm"><Head cols={['#', 'hPic', 'hStatus', 'name', 'nickname', 'hEvent', 'level', 'weapon']} /><tbody>
        {u.rift.list.map((r, n) => {
          const g = (r.gender === 'female' ? 'female' : 'male');          // look block by gender
          return (
            <Row key={r.id} id={r.id} cells={[n + 1, thumb(r.id, 'nomask_era_front'), status(r.id, 'nomask_era_front'), loc(r.name, locale), loc(r.nickname, locale) || '—', evName(r.event_id), `Lv.${r.level ?? '—'}`, weapon(r.weapon)]}>
              <div className="space-y-3">
                <div className="text-sm font-semibold">{t('nomask')}</div>
                <CharPics code={code} charId={r.id} prefix="nomask_" groups={RIFT} pics={pics[r.id] ?? []} reload={reloadPics} all />
                <div className="flex items-center gap-1 text-sm font-semibold">{t('mask')}
                  {[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setLv(n)}
                    className={`rounded px-2 py-0.5 text-xs ${lv === n ? 'bg-slate-600 text-white' : 'border'}`}>Lv.{n}</button>)}
                </div>
                <CharPics code={code} charId={r.id} prefix={`lv${lv}_mask_`} groups={RIFT} pics={pics[r.id] ?? []} reload={reloadPics} />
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
