'use client';
// 經濟模擬 (owner 12-01; v2 12-03: a crowd of players, real fights, gems): type candidate wages and the unpaid days, run every scenario
// (setting econ_scenarios, editable here) through POST /admin/econ-sim/run, see each one's coins per day (mean and the
// 10%-90% band) and a summary. Nothing is saved until 「儲存情境」 or 「套用這組日薪」 is pressed.
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type Names = Record<string, string>;
type Scenario = { id: string; name: Names; visits: number; bet: number; away: number[][]; maids: Record<string, number>;
                  hires: { day: number; level: number }[]; trains: { day: number; from: number; count: number }[];
                  share?: number; gem_skip?: number;   // owner 12-03: players of this type in the crowd, share of them who skip with gems
                  gem_packs?: Pack[] };                // owner 12-04: 寶石包 bought a day, from 商城
type Pack = { item: string; per_day: number; currency: string };
type ShopItem = { id: string; name: Names; prices: Record<string, number> | null; active: boolean };   // GET /admin/shop/items
type Lv = { mean: number; p10: number; p90: number };      // 玩家等級 at the end of a day
type Day = { mean: number; p10: number; p90: number; maids: number };
type Params = { wages: Record<string, number>; unpaid_days: number; days: number; runs: number; players?: number; npcs?: number; events_per_day?: number | null; win_rates?: number[] };   // win_rates: runs saved before 12-03
type NpcDay = { ahead_pct: number | null; paused: number };   // econ_sim.run npc_days
type Saved = { id: string; name: string; created_at: number; params: Params };   // the list carries every parameter (no results)
type Result = { scenario: string; name: Names; players?: number; win_rate?: number; days: Day[]; totals: Record<string, number>; left: number;
                fights_a_day?: number; event_loss?: number | null; coin_per_min?: number | null; gem_in_coins?: number | null;
                levels?: Lv[] | null; xp_by_code?: Record<string, number> };   // 玩家等級 (owner 12-04)   // ? = runs saved before 12-03 lack it
const LEVELS = ['1', '2', '3', '4', '5'];
const TOT = ['slot', 'battle', 'raid', 'robbed', 'fee', 'wage', 'training', 'gem_in', 'gem_out'] as const;   // per day, in this order
const inp = 'rounded border px-2 py-1 w-24';
const n0 = (v: number) => Math.round(v).toLocaleString();
const PUT = (key: string, value: unknown) => api(`/settings/${key}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value }) });
// short text forms for the table: away "1-7, 20-22"; hires "10:1, 20:4" (day:level); trains "15:1x2" (day:from x count)
const awayTxt = (a: number[][]) => a.map(([x, y]) => `${x}-${y}`).join(', ');
const hireTxt = (h: Scenario['hires']) => h.map((x) => `${x.day}:${x.level}`).join(', ');
const trainTxt = (t: Scenario['trains']) => t.map((x) => `${x.day}:${x.from}x${x.count}`).join(', ');
const parts = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);
const awayOf = (s: string) => parts(s).map((x) => x.split('-').map(Number));
const hireOf = (s: string) => parts(s).map((x) => { const [d, l] = x.split(':').map(Number); return { day: d, level: l }; });
const trainOf = (s: string) => parts(s).map((x) => { const [d, r] = x.split(':'); const [f, c] = r.split('x').map(Number); return { day: Number(d), from: f, count: c || 1 }; });

export default function EconSimPage() {
  const t = useTranslations('econ_sim');                             // 4 languages (i18n/locales/*.json "econ_sim")
  const loc = useLocale().replace('-', '_').toLowerCase();           // zh-TW -> zh_tw (the names' keys)
  const [wages, setWages] = useState<Record<string, number>>({});    // candidates, not saved
  const [unpaid, setUnpaid] = useState(0);
  const [players, setPlayers] = useState(100);                       // the crowd (owner 12-03; replaces 勝率)
  const [npcs, setNpcs] = useState(0);                               // NPC players (owner 12-03; npc_rules acts for them)
  const [feeOv, setFeeOv] = useState(0);                             // events run with a SIM-only fee (econ_fee_overrides, owner 12-03)
  const [npcDays, setNpcDays] = useState<NpcDay[]>([]);              // a day: NPCs ahead of people (%), share of runs paused
  const [epd, setEpd] = useState<number | ''>('');                   // events a day: '' = setting events_per_day (tried here, never saved)
  const [days, setDays] = useState(30);
  const [runs, setRuns] = useState(20);
  const [unset, setUnset] = useState<string[]>([]);                  // settings with no value (the run says)
  const [sc, setSc] = useState<Scenario[]>([]);
  const [res, setRes] = useState<Result[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [saved, setSaved] = useState<Saved[]>([]);                   // 已儲存 list
  const [name, setName] = useState('');                              // the name to save under
  const [openId, setOpenId] = useState<string | null>(null);         // the saved run shown now
  const [packs, setPacks] = useState<ShopItem[]>([]);                // 寶石包 on sale (real money)
  const loadSaved = () => api<Saved[]>('/econ-sim/runs').then(setSaved).catch(() => {});

  useEffect(() => {                                                  // start from what is saved
    api<{ value: Record<string, number> }>('/settings/maid_wage_by_level').then((r) => setWages(r.value)).catch(() => {});
    api<{ value: number }>('/settings/unpaid_days_to_leave').then((r) => setUnpaid(r.value)).catch(() => {});
    api<{ value: number }>('/settings/events_per_day').then((r) => setEpd(r.value)).catch(() => {});   // the game's value to start from
    api<{ value: Scenario[] }>('/settings/econ_scenarios').then((r) => setSc(r.value)).catch((e) => setMsg(e.message));
    loadSaved();
    api<ShopItem[]>('/shop/items').then((r) => setPacks(r.filter((x) => x.active && x.prices))).catch(() => setPacks([]));
  }, []);
  const edit = (i: number, patch: Partial<Scenario>) => setSc(sc.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const add = () => setSc([...sc, { ...(sc[sc.length - 1] ?? {} as Scenario), id: Math.random().toString(36).slice(2, 8),
                                    name: { zh_tw: '', zh_cn: '', ja: '', en: '' } }]);   // a copy of the last row to edit
  const params = () => ({ wages, unpaid_days: unpaid, days, runs, players, npcs, events_per_day: epd === '' ? null : epd });
  const run = () => {
    setBusy(true); setMsg('');
    api<{ results: Result[]; unset: string[]; npc_days?: NpcDay[]; fee_overrides?: number }>('/econ-sim/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params()) })
      .then((r) => { setRes(r.results); setUnset(r.unset ?? []); setNpcDays(r.npc_days ?? []); setFeeOv(r.fee_overrides ?? 0); setOpenId(null); }).catch((e) => setMsg(e.message)).finally(() => setBusy(false));   // new results: not saved yet
  };
  const save = () => api<Saved>('/econ-sim/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, params: params(), results: { results: res, npc_days: npcDays } }) })
    .then((r) => { setOpenId(r.id); setName(''); setMsg(t('run_saved', { name: r.name })); loadSaved(); }).catch((e) => setMsg(e.message));
  const open = (id: string) => api<Saved & { params: Params & { scenarios: Scenario[] }; results: { results: Result[]; npc_days?: NpcDay[] } }>(`/econ-sim/runs/${id}`).then((r) => {
    setWages(r.params.wages); setUnpaid(r.params.unpaid_days); setUnset([]);
    setDays(r.params.days); setRuns(r.params.runs); if (r.params.players) setPlayers(r.params.players); setNpcs(r.params.npcs ?? 0); setNpcDays(r.results.npc_days ?? []); setEpd(r.params.events_per_day ?? '');
    setSc(r.params.scenarios);                                       // the scenarios of that time (shown; saved over the live ones only with 儲存情境)
    setRes(r.results.results); setOpenId(r.id);
    setMsg(t('run_opened', { name: r.name }));
  }).catch((e) => setMsg(e.message));
  const remove = (s: Saved) => {                                     // after a confirm
    if (!confirm(t('run_delete_confirm', { name: s.name }))) return;
    api(`/econ-sim/runs/${s.id}`, { method: 'DELETE' }).then(() => { if (openId === s.id) setOpenId(null); loadSaved(); setMsg(t('run_deleted', { name: s.name })); })
      .catch((e) => setMsg(e.message));
  };
  const apply = () => {                                              // only when pressed, after a confirm
    if (!confirm(t('apply_confirm'))) return;
    Promise.all([PUT('maid_wage_by_level', wages), PUT('unpaid_days_to_leave', unpaid)]).then(() => setMsg(t('applied'))).catch((e) => setMsg(e.message));
  };

  return <div className="space-y-5">
    <Breadcrumbs />
    {msg && <div className="text-sm text-slate-600">{msg}</div>}

    {saved.length > 0 && <section className="space-y-1 overflow-x-auto">{/* every saved parameter list, 載入 / 刪除 on each row (owner 12-01) */}
      <h2 className="font-semibold">{t('saved_runs')}</h2>
      <table className="text-sm"><thead><tr>
        {['run_name', 'run_time', ...LEVELS.map((lv) => `lv${lv}`), 'unpaid', 'r_players', 'days', 'runs', ''].map((k) =>
          <th key={k} className="px-2 text-left">{k.startsWith('lv') ? t('level', { lv: k.slice(2) }) : k ? t(k) : ''}</th>)}</tr></thead>
      <tbody>{saved.map((s) => <tr key={s.id} className={openId === s.id ? 'bg-amber-50' : ''}>
        <td className="px-2">{s.name}</td>
        <td className="px-2 whitespace-nowrap">{new Date(s.created_at).toLocaleString()}</td>
        {LEVELS.map((lv) => <td key={lv} className="px-2 text-right">{n0(s.params.wages[lv] ?? 0)}</td>)}
        <td className="px-2 text-right">{s.params.unpaid_days}</td>
        <td className="px-2">{s.params.players ?? (s.params.win_rates ?? []).map((x) => `${Math.round(x * 100)}%`).join('、')}</td>{/* old runs: their win rates */}
        <td className="px-2 text-right">{s.params.days}</td>
        <td className="px-2 text-right">{s.params.runs}</td>
        <td className="px-2 whitespace-nowrap">
          <button onClick={() => open(s.id)} className="rounded bg-slate-800 px-3 py-0.5 text-white">{t('run_load')}</button>
          <button onClick={() => remove(s)} className="ml-2 text-red-600">{t('remove')}</button></td>
      </tr>)}</tbody></table>
    </section>}

    <section className="space-y-2">{/* the candidates */}
      <h2 className="font-semibold">{t('wages')}</h2>
      <div className="flex flex-wrap gap-3">{LEVELS.map((lv) => <label key={lv} className="flex items-center gap-1">
        <span>{t('level', { lv })}</span>
        <input className={inp} type="number" value={wages[lv] ?? ''} onChange={(e) => setWages({ ...wages, [lv]: Number(e.target.value) })} /></label>)}</div>
      <div className="flex flex-wrap gap-4">
        <label className="flex items-center gap-1">{t('unpaid')}<input className={inp} type="number" value={unpaid} onChange={(e) => setUnpaid(Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('events_per_day')}<input className={inp} type="number" value={epd} onChange={(e) => setEpd(e.target.value === '' ? '' : Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('players')}<input className={inp} type="number" value={players} onChange={(e) => setPlayers(Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('npcs')}<input className={inp} type="number" min={0} value={npcs} onChange={(e) => setNpcs(Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('days')}<input className={inp} type="number" value={days} onChange={(e) => setDays(Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('runs')}<input className={inp} type="number" value={runs} onChange={(e) => setRuns(Number(e.target.value))} /></label>
      </div>
    </section>

    <section className="space-y-2 overflow-x-auto">{/* the scenarios */}
      <h2 className="font-semibold">{t('scenarios')}</h2>
      <table className="text-sm"><thead><tr>{['name', 'share', 'visits', 'bet', 'away', 'hires', 'trains', 'gem_skip', 'gem_packs', ''].map((k) =>
        <th key={k} className="px-1 text-left">{k.startsWith('lv') ? t('level', { lv: k.slice(2) }) : k ? t(`col_${k}`) : ''}</th>)}</tr></thead>
      <tbody>{sc.map((s, i) => <tr key={s.id}>
        <td><input className="rounded border px-1 w-28" value={s.name[loc] ?? ''} onChange={(e) => edit(i, { name: { ...s.name, [loc]: e.target.value } })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.share ?? 0} onChange={(e) => edit(i, { share: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.visits} onChange={(e) => edit(i, { visits: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.bet} onChange={(e) => edit(i, { bet: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-20" defaultValue={awayTxt(s.away)} onBlur={(e) => edit(i, { away: awayOf(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-24" defaultValue={hireTxt(s.hires)} onBlur={(e) => edit(i, { hires: hireOf(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-24" defaultValue={trainTxt(s.trains)} onBlur={(e) => edit(i, { trains: trainOf(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-16" type="number" step="0.01" value={s.gem_skip ?? 0} onChange={(e) => edit(i, { gem_skip: Number(e.target.value) })} /></td>{/* 0.01 = 1% */}
        <td><Packs list={s.gem_packs ?? []} items={packs} loc={loc} t={t} set={(v) => edit(i, { gem_packs: v })} /></td>
        <td><button onClick={() => setSc(sc.filter((_, j) => j !== i))} className="text-red-600">{t('remove')}</button></td>
      </tr>)}</tbody></table>
      <p className="text-xs text-slate-500">{t('formats')}</p>
      <div className="flex gap-2">
        <button onClick={add} className="rounded bg-slate-100 px-3 py-1">{t('add')}</button>
        <button onClick={() => PUT('econ_scenarios', sc).then(() => setMsg(t('saved'))).catch((e) => setMsg(e.message))} className="rounded bg-slate-100 px-3 py-1">{t('save')}</button>
        <button onClick={run} disabled={busy} className="rounded bg-slate-800 px-3 py-1 text-white">{busy ? t('running') : t('run')}</button>
        <button onClick={apply} className="rounded border border-amber-600 px-3 py-1 text-amber-700">{t('apply')}</button>
      </div>
    </section>

    {res && <section className="space-y-3">{/* the answer */}
      {!openId && <div className="flex items-center gap-2">
        <input className="rounded border px-2 py-1 w-64" placeholder={t('run_name')} value={name} onChange={(e) => setName(e.target.value)} />
        <button onClick={save} disabled={!name.trim()} className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40">{t('run_save')}</button>
      </div>}
      {openId && <p className="text-sm text-amber-700">{t('run_viewing')}</p>}
      {!openId && feeOv > 0 && <p className="text-sm text-amber-700">{t('fee_overrides', { n: feeOv })}</p>}{/* SIM-only fees in this run */}
      {unset.length > 0 && <p className="text-sm text-amber-700">{t('unset', { keys: unset.join('、') })}</p>}   {/* settings with no value */}
      <table className="text-sm"><thead><tr>{['name', 'players', 'end', 'p10', 'p90', ...TOT, 'fights', 'ev_loss', 'cpm', 'gem_coins', 'share', 'left'].map((k) => <th key={k} className="px-2 text-right first:text-left">{t(`r_${k}`)}</th>)}</tr></thead>
      <tbody>{res.map((r) => { const end = r.days[r.days.length - 1]; const inc = r.totals.slot + r.totals.battle + r.totals.raid;
        return <tr key={`${r.scenario}${r.win_rate}`} className={end.mean < 0 || r.left > 0 ? 'text-red-700' : ''}>
          <td className="px-2">{r.name[loc]}</td><td className="px-2 text-right">{r.players ?? `${Math.round((r.win_rate ?? 0) * 100)}%`}</td>
          <td className="px-2 text-right">{n0(end.mean)}</td><td className="px-2 text-right">{n0(end.p10)}</td><td className="px-2 text-right">{n0(end.p90)}</td>
          {TOT.map((k) => <td key={k} className="px-2 text-right">{r.totals[k] != null ? n0(r.totals[k]) : '–'}</td>)}
          <td className="px-2 text-right">{r.fights_a_day != null ? r.fights_a_day.toFixed(1) : '–'}</td>
          <td className="px-2 text-right">{r.event_loss != null ? `${Math.round(r.event_loss * 100)}%` : '–'}</td>{/* what simulate() gave */}
          <td className="px-2 text-right">{r.coin_per_min != null ? n0(r.coin_per_min) : '–'}</td>
          <td className="px-2 text-right font-semibold">{r.gem_in_coins != null ? n0(r.gem_in_coins) : '–'}</td>{/* 1 gem ≈ coins */}
          <td className="px-2 text-right">{inc ? `${Math.round((r.totals.wage / inc) * 100)}%` : '–'}</td>
          <td className="px-2 text-right">{r.left.toFixed(1)}</td></tr>; })}</tbody></table>
      {npcDays.length > 0 && <table className="text-sm"><caption className="text-left font-semibold">{t('npc_days')}</caption>{/* owner 12-03: pause / resume */}
        <thead><tr><th className="px-2 text-left">{t('npc_day')}</th><th className="px-2 text-right">{t('npc_ahead')}</th><th className="px-2 text-right">{t('npc_paused')}</th></tr></thead>
        <tbody>{npcDays.map((d, i) => <tr key={i}><td className="px-2">{i + 1}</td>
          <td className="px-2 text-right">{d.ahead_pct != null ? `${d.ahead_pct.toFixed(1)}%` : '–'}</td><td className="px-2 text-right">{Math.round(d.paused * 100)}%</td></tr>)}</tbody></table>}
      {res.some((r) => r.levels) && <div className="overflow-x-auto"><table className="text-sm"><caption className="text-left font-semibold">{t('levels_title')}</caption>
        <thead><tr><th className="px-2 text-left">{t('r_name')}</th>{(res.find((r) => r.levels)?.levels ?? []).map((_, d) => <th key={d} className="px-2 text-right">{d + 1}</th>)}</tr></thead>
        <tbody>{res.filter((r) => r.levels).map((r) => <tr key={`lv${r.scenario}`}><td className="px-2">{r.name[loc]}</td>
          {(r.levels ?? []).map((d, i) => <td key={i} className="px-2 text-right whitespace-nowrap" title={`p10 ${d.p10} / p90 ${d.p90}`}>{d.mean.toFixed(1)}</td>)}</tr>)}</tbody></table>
        <p className="text-xs text-slate-500">{t('levels_help')}</p></div>}
      {res.some((r) => r.xp_by_code && Object.keys(r.xp_by_code).length) && (() => {
        const codes = [...new Set(res.flatMap((r) => Object.keys(r.xp_by_code ?? {})))].sort();   // codes that gave xp
        return <div className="overflow-x-auto"><table className="text-sm"><caption className="text-left font-semibold">{t('xp_title')}</caption>
          <thead><tr><th className="px-2 text-left">{t('r_name')}</th>{codes.map((c) => <th key={c} className="px-2 text-right font-mono">{c}</th>)}</tr></thead>
          <tbody>{res.map((r) => <tr key={`xp${r.scenario}`}><td className="px-2">{r.name[loc]}</td>
            {codes.map((c) => <td key={c} className="px-2 text-right">{r.xp_by_code?.[c] != null ? n0(r.xp_by_code[c]) : '–'}</td>)}</tr>)}</tbody></table>
          <p className="text-xs text-slate-500">{t('xp_help')}</p></div>; })()}
      <p className="text-sm text-slate-600">{t('chart_help')}</p>
      <div className="grid gap-4 md:grid-cols-2">{res.map((r) => <Chart key={`${r.scenario}${r.win_rate}`} r={r} t={t}
        title={r.players != null ? t('chart_title_n', { name: r.name[loc], n: r.players }) : t('chart_title', { name: r.name[loc], rate: Math.round((r.win_rate ?? 0) * 100) })} />)}</div>
    </section>}
  </div>;
}

function Packs({ list, items, loc, t, set }: { list: Pack[]; items: ShopItem[]; loc: string;
                 t: ReturnType<typeof useTranslations>; set: (v: Pack[]) => void }) {
  // owner 12-04: a scenario's 寶石包 a day: which 商城 item, how many a day, which currency (from the item's prices)
  const up = (i: number, patch: Partial<Pack>) => set(list.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  return <div className="space-y-1">{list.map((x, i) => { const it = items.find((y) => y.id === x.item);
    return <div key={i} className="flex items-center gap-1">
      <select className="rounded border px-1" value={x.item} onChange={(e) => { const n = items.find((y) => y.id === e.target.value);
        up(i, { item: e.target.value, currency: Object.keys(n?.prices ?? {})[0] ?? '' }); }}>
        {!it && <option value={x.item}>{t('pack_gone')}</option>}
        {items.map((y) => <option key={y.id} value={y.id}>{y.name[loc] ?? y.id}</option>)}</select>
      <input className="rounded border px-1 w-12" type="number" min={0} value={x.per_day} onChange={(e) => up(i, { per_day: Number(e.target.value) })} />
      <span className="text-xs">{t('pack_per_day')}</span>
      <select className="rounded border px-1" value={x.currency} onChange={(e) => up(i, { currency: e.target.value })}>
        {Object.keys(it?.prices ?? {}).map((c) => <option key={c} value={c}>{c}</option>)}</select>
      <button onClick={() => set(list.filter((_, j) => j !== i))} className="text-red-600">×</button></div>; })}
    {items.length > 0 && <button onClick={() => set([...list, { item: items[0].id, per_day: 1, currency: Object.keys(items[0].prices ?? {})[0] ?? '' }])}
      className="rounded bg-slate-100 px-2 text-xs">{t('pack_add')}</button>}
  </div>;
}

function Chart({ r, title, t }: { r: Result; title: string; t: ReturnType<typeof useTranslations> }) {
  // coins per day: the 10%-90% band and the mean line (SVG, as the 對戰 simulator)
  const W = 520, H = 236, P = 22, L = 56, B = 30;                     // left room for the coin labels, bottom for the days + axis name
  const hi = Math.max(1, ...r.days.map((d) => d.p90)), lo = Math.min(0, ...r.days.map((d) => d.p10));
  const x = (i: number) => L + (i / Math.max(1, r.days.length - 1)) * (W - L - P);
  const y = (v: number) => H - B - ((v - lo) / (hi - lo)) * (H - B - P);   // top P: room for the axis name
  const short = (v: number) => (Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : Math.abs(v) >= 1e3 ? `${Math.round(v / 1e3)}K` : `${Math.round(v)}`);
  const end = r.days[r.days.length - 1], last = end;
  const inc = r.totals.slot + r.totals.battle + r.totals.raid;      // coins in a day
  const spend = r.totals.fee + r.totals.wage + r.totals.training + r.totals.robbed;   // coins out a day
  const band = [...r.days.map((d, i) => `${x(i)},${y(d.p90)}`), ...r.days.map((d, i) => `${x(i)},${y(d.p10)}`).reverse()].join(' ');
  return <figure className="rounded border p-2">
    <figcaption className="mb-1 text-sm font-medium">{title}</figcaption>
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full">
      <line x1={L} x2={W - P} y1={y(0)} y2={y(0)} stroke="#cbd5e1" />
      <text x={L - 4} y={y(hi) + 4} textAnchor="end" fontSize={10} fill="#64748b">{short(hi)}</text>
      <text x={L - 4} y={y(0) + 4} textAnchor="end" fontSize={10} fill="#64748b">0</text>
      {lo < 0 && <text x={L - 4} y={y(lo)} textAnchor="end" fontSize={10} fill="#64748b">{short(lo)}</text>}
      <text x={L} y={H - 16} fontSize={10} fill="#64748b">1</text>
      <text x={W - P} y={H - 16} textAnchor="end" fontSize={10} fill="#64748b">{r.days.length}</text>
      <text x={(L + W) / 2} y={H - 3} textAnchor="middle" fontSize={11} fill="#475569">{t('axis_x')}</text>
      <text x={L - 4} y={12} textAnchor="end" fontSize={11} fill="#475569">{t('axis_y')}</text>
      <polygon points={band} fill="#93c5fd" opacity={0.35} />
      <polyline points={r.days.map((d, i) => `${x(i)},${y(d.mean)}`).join(' ')} fill="none" stroke="#1d4ed8" strokeWidth={2} />
    </svg>
    <div className="mt-1 flex gap-4 text-xs text-slate-600">
      <span className="flex items-center gap-1"><span className="inline-block h-0.5 w-5 bg-blue-700" />{t('legend_mean')}</span>
      <span className="flex items-center gap-1"><span className="inline-block h-3 w-5 bg-blue-300/40" />{t('legend_band')}</span></div>
    <p className="mt-2 text-sm leading-6">{t('chart_desc', { end: n0(end.mean), p10: n0(end.p10), p90: n0(end.p90), days: r.days.length,
      income: n0(inc), spend: n0(spend), wage: n0(r.totals.wage), maids: last.maids.toFixed(1), left: r.left.toFixed(1) })}</p>
  </figure>;
}
