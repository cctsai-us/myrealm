'use client';
// 經濟模擬 (owner 12-01): type candidate wages (by level) and the unpaid days, pick win rates, run every scenario
// (setting econ_scenarios, editable here) through POST /admin/econ-sim/run, see each one's coins per day (mean and the
// 10%-90% band) and a summary. Nothing is saved until 「儲存情境」 or 「套用這組日薪」 is pressed.
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type Names = Record<string, string>;
type Scenario = { id: string; name: Names; visits: number; bet: number; away: number[][]; maids: Record<string, number>;
                  hires: { day: number; level: number }[]; trains: { day: number; from: number; count: number }[];
                  robbed_per_week: number; victim_vault: number; raider_stats: Record<string, number> };
type Day = { mean: number; p10: number; p90: number; maids: number };
type Params = { wages: Record<string, number>; unpaid_days: number; win_rates: number[]; days: number; runs: number; slot_mode: string | null };
type Saved = { id: string; name: string; created_at: number; params: Params };   // the list carries every parameter (no results)
type Result = { scenario: string; name: Names; win_rate: number; days: Day[]; totals: Record<string, number>; left: number };
const LEVELS = ['1', '2', '3', '4', '5'];
const TOT = ['slot', 'battle', 'raid', 'robbed', 'fee', 'wage', 'training'] as const;   // per day, in this order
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
  const [rates, setRates] = useState('0.3, 0.5, 0.7');
  const [days, setDays] = useState(30);
  const [runs, setRuns] = useState(200);
  const [mode, setMode] = useState('');                              // '' = the slot as set now
  const [sc, setSc] = useState<Scenario[]>([]);
  const [res, setRes] = useState<Result[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [saved, setSaved] = useState<Saved[]>([]);                   // 已儲存 list
  const [name, setName] = useState('');                              // the name to save under
  const [openId, setOpenId] = useState<string | null>(null);         // the saved run shown now
  const loadSaved = () => api<Saved[]>('/econ-sim/runs').then(setSaved).catch(() => {});

  useEffect(() => {                                                  // start from what is saved
    api<{ value: Record<string, number> }>('/settings/maid_wage_by_level').then((r) => setWages(r.value)).catch(() => {});
    api<{ value: number }>('/settings/unpaid_days_to_leave').then((r) => setUnpaid(r.value)).catch(() => {});
    api<{ value: Scenario[] }>('/settings/econ_scenarios').then((r) => setSc(r.value)).catch((e) => setMsg(e.message));
    loadSaved();
  }, []);
  const edit = (i: number, patch: Partial<Scenario>) => setSc(sc.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const add = () => setSc([...sc, { ...(sc[sc.length - 1] ?? {} as Scenario), id: Math.random().toString(36).slice(2, 8),
                                    name: { zh_tw: '', zh_cn: '', ja: '', en: '' } }]);   // a copy of the last row to edit
  const params = () => ({ wages, unpaid_days: unpaid, win_rates: parts(rates).map(Number), days, runs, slot_mode: mode || null });
  const run = () => {
    setBusy(true); setMsg('');
    api<{ results: Result[] }>('/econ-sim/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params()) })
      .then((r) => { setRes(r.results); setOpenId(null); }).catch((e) => setMsg(e.message)).finally(() => setBusy(false));   // new results: not saved yet
  };
  const save = () => api<Saved>('/econ-sim/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, params: params(), results: { results: res } }) })
    .then((r) => { setOpenId(r.id); setName(''); setMsg(t('run_saved', { name: r.name })); loadSaved(); }).catch((e) => setMsg(e.message));
  const open = (id: string) => api<Saved & { params: Params & { scenarios: Scenario[] }; results: { results: Result[] } }>(`/econ-sim/runs/${id}`).then((r) => {
    setWages(r.params.wages); setUnpaid(r.params.unpaid_days); setRates(r.params.win_rates.join(', '));
    setDays(r.params.days); setRuns(r.params.runs); setMode(r.params.slot_mode ?? '');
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
    <Breadcrumbs items={[{ label: t('title') }]} />
    {msg && <div className="text-sm text-slate-600">{msg}</div>}

    {saved.length > 0 && <section className="space-y-1 overflow-x-auto">{/* every saved parameter list, 載入 / 刪除 on each row (owner 12-01) */}
      <h2 className="font-semibold">{t('saved_runs')}</h2>
      <table className="text-sm"><thead><tr>
        {['run_name', 'run_time', ...LEVELS.map((lv) => `lv${lv}`), 'unpaid', 'r_rate', 'days', 'runs', 'slot_mode', ''].map((k) =>
          <th key={k} className="px-2 text-left">{k.startsWith('lv') ? t('level', { lv: k.slice(2) }) : k ? t(k) : ''}</th>)}</tr></thead>
      <tbody>{saved.map((s) => <tr key={s.id} className={openId === s.id ? 'bg-amber-50' : ''}>
        <td className="px-2">{s.name}</td>
        <td className="px-2 whitespace-nowrap">{new Date(s.created_at).toLocaleString()}</td>
        {LEVELS.map((lv) => <td key={lv} className="px-2 text-right">{n0(s.params.wages[lv] ?? 0)}</td>)}
        <td className="px-2 text-right">{s.params.unpaid_days}</td>
        <td className="px-2">{s.params.win_rates.map((x) => `${Math.round(x * 100)}%`).join('、')}</td>
        <td className="px-2 text-right">{s.params.days}</td>
        <td className="px-2 text-right">{s.params.runs}</td>
        <td className="px-2">{t(`mode_${s.params.slot_mode || 'now'}`)}</td>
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
        <label className="flex items-center gap-1">{t('rates')}<input className="rounded border px-2 py-1 w-40" value={rates} onChange={(e) => setRates(e.target.value)} /></label>
        <label className="flex items-center gap-1">{t('days')}<input className={inp} type="number" value={days} onChange={(e) => setDays(Number(e.target.value))} /></label>
        <label className="flex items-center gap-1">{t('slot_mode')}<select className="rounded border px-2 py-1" value={mode} onChange={(e) => setMode(e.target.value)}>
          {['', 'paytable', 'random'].map((m) => <option key={m} value={m}>{t(`mode_${m || 'now'}`)}</option>)}</select></label>
        <label className="flex items-center gap-1">{t('runs')}<input className={inp} type="number" value={runs} onChange={(e) => setRuns(Number(e.target.value))} /></label>
      </div>
    </section>

    <section className="space-y-2 overflow-x-auto">{/* the scenarios */}
      <h2 className="font-semibold">{t('scenarios')}</h2>
      <table className="text-sm"><thead><tr>{['name', 'visits', 'bet', 'away', ...LEVELS.map((lv) => `lv${lv}`), 'hires', 'trains', 'robbed', 'victim', 'stats', ''].map((k) =>
        <th key={k} className="px-1 text-left">{k.startsWith('lv') ? t('level', { lv: k.slice(2) }) : k ? t(`col_${k}`) : ''}</th>)}</tr></thead>
      <tbody>{sc.map((s, i) => <tr key={s.id}>
        <td><input className="rounded border px-1 w-28" value={s.name[loc] ?? ''} onChange={(e) => edit(i, { name: { ...s.name, [loc]: e.target.value } })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.visits} onChange={(e) => edit(i, { visits: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.bet} onChange={(e) => edit(i, { bet: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-20" defaultValue={awayTxt(s.away)} onBlur={(e) => edit(i, { away: awayOf(e.target.value) })} /></td>
        {LEVELS.map((lv) => <td key={lv}><input className="rounded border px-1 w-12" type="number" value={s.maids[lv] ?? 0}
          onChange={(e) => edit(i, { maids: { ...s.maids, [lv]: Number(e.target.value) } })} /></td>)}
        <td><input className="rounded border px-1 w-24" defaultValue={hireTxt(s.hires)} onBlur={(e) => edit(i, { hires: hireOf(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-24" defaultValue={trainTxt(s.trains)} onBlur={(e) => edit(i, { trains: trainOf(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-14" type="number" value={s.robbed_per_week} onChange={(e) => edit(i, { robbed_per_week: Number(e.target.value) })} /></td>
        <td><input className="rounded border px-1 w-24" type="number" value={s.victim_vault} onChange={(e) => edit(i, { victim_vault: Number(e.target.value) })} /></td>
        <td className="whitespace-nowrap">{['strength', 'intelligence', 'endurance'].map((k) => <input key={k} title={t(`stat_${k}`)} className="rounded border px-1 w-12"
          type="number" value={s.raider_stats[k] ?? 0} onChange={(e) => edit(i, { raider_stats: { ...s.raider_stats, [k]: Number(e.target.value) } })} />)}</td>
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
      <table className="text-sm"><thead><tr>{['name', 'rate', 'end', 'p10', 'p90', ...TOT, 'share', 'left'].map((k) => <th key={k} className="px-2 text-right first:text-left">{t(`r_${k}`)}</th>)}</tr></thead>
      <tbody>{res.map((r) => { const end = r.days[r.days.length - 1]; const inc = r.totals.slot + r.totals.battle + r.totals.raid;
        return <tr key={`${r.scenario}${r.win_rate}`} className={end.mean < 0 || r.left > 0 ? 'text-red-700' : ''}>
          <td className="px-2">{r.name[loc]}</td><td className="px-2 text-right">{Math.round(r.win_rate * 100)}%</td>
          <td className="px-2 text-right">{n0(end.mean)}</td><td className="px-2 text-right">{n0(end.p10)}</td><td className="px-2 text-right">{n0(end.p90)}</td>
          {TOT.map((k) => <td key={k} className="px-2 text-right">{n0(r.totals[k])}</td>)}
          <td className="px-2 text-right">{inc ? `${Math.round((r.totals.wage / inc) * 100)}%` : '–'}</td>
          <td className="px-2 text-right">{r.left.toFixed(1)}</td></tr>; })}</tbody></table>
      <p className="text-sm text-slate-600">{t('chart_help')}</p>
      <div className="grid gap-4 md:grid-cols-2">{res.map((r) => <Chart key={`${r.scenario}${r.win_rate}`} r={r} t={t}
        title={t('chart_title', { name: r.name[loc], rate: Math.round(r.win_rate * 100) })} />)}</div>
    </section>}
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
