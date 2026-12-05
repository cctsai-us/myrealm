'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › 角色屬性 (owner 12-03): stat ranges by level, stamina, training, wages; edit, see the sums, 儲存 writes.
// Owner 12-05: stamina regen and training are formulas; their results are shown under them as they are typed.
import { useEffect, useState } from 'react';                         // form state, load once
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › 角色屬性
import { useSort } from '@/lib/useSort';                             // click a header to sort

const LV = ['1', '2', '3', '4', '5'];                                // levels, as the settings key them
const STATS = ['strength', 'intelligence', 'endurance'] as const;    // the ranged stats (level_stat_ranges.stats)
type N = number | '';                                                // '' = not set yet (left empty, never saved)
type Ranges = { stats: Record<string, Record<string, number[]>>; grades: Record<string, string> };
type Train = { fee: string; hours: string; gain: string; max_per_level: Record<string, N>; gems_per_hour: N };   // owner 12-05: formulas of Lv (maid_life.check_training)
type TrRow = { lv: number; fee: number; hours: number; gains: number[]; avg: number; n: number; fee_n: number; hours_n: number; min_n: number; max_n: number; avg_n: number };
type TrTable = { random: number[] | null; rows: TrRow[]; total: { fee: number; hours: number; min: number; max: number; avg: number; n: number }; stats: number; all: { fee: number; hours: number } };
const inp = 'rounded border px-2 py-1 w-24 text-right';              // one look for every number box

export default function StatsRules() {
  const t = useTranslations('stats');                                // this page's labels
  const [rg, setRg] = useState<Ranges | null>(null);                 // ① level_stat_ranges
  const [st, setSt] = useState<{ max: N; regen: string }>({ max: '', regen: '' });   // ② stamina_max, stamina_regen.full_minutes (owner 12-05: a formula of M T Lv)
  const [rt, setRt] = useState<{ M: number; T: number[]; rows: { lv: number; minutes: number[]; per_hour: number | null }[] } | null>(null);   // minutes to full by level (server: the game's own function)
  const [rtErr, setRtErr] = useState('');                           // the formula's error, shown under it
  const [tr, setTr] = useState<Train>({ fee: '', hours: '', gain: '', max_per_level: Object.fromEntries(LV.map((l) => [l, ''])), gems_per_hour: '' });   // ③
  const [tt, setTt] = useState<TrTable | null>(null);              // ③ results of the typed formulas (server: the game's own formula tool)
  const [ttErr, setTtErr] = useState('');                           // the formulas' error
  const [wage, setWage] = useState<{ wage: string; bonus: string }>({ wage: '', bonus: '' });   // ④ maid_wage / maid_bonus formulas (owner 12-05)
  const [pt, setPt] = useState<{ ns: number[]; days: number | null; rows: { lv: number; wage: number; debt: number | null; bonus: number[] }[] } | null>(null);   // ④ results
  const [ptErr, setPtErr] = useState('');
  const [unpaid, setUnpaid] = useState<N>('');                       // ④ unpaid_days_to_leave
  const [sm, setSm] = useState<number | null>(null);                 // starting_maids (read only: the sums box)
  const [orig, setOrig] = useState<Record<string, string>>({});      // what was loaded, to save only what changed
  const [msg, setMsg] = useState('');                                // last result / the server's reason

  const get = <T,>(k: string) => api<{ value: T }>(`/settings/${k}`).then((r) => r.value).catch(() => undefined);   // 404 = not set
  const full = (o: object): boolean => Object.values(o).every((v) => v !== '' && (typeof v !== 'object' || v === null || full(v)));   // nothing left empty
  const now = (a: Ranges | null | undefined = rg, b: N | undefined = st.max, c: string | undefined = st.regen, d: Train | undefined = tr,
               e: { wage: string; bonus: string } | undefined = wage, f: N | undefined = unpaid) => ({
    level_stat_ranges: a, stamina_max: b, stamina_regen: c ? { full_minutes: c } : '', training_rules: d && d.fee && d.hours && d.gain ? { ...d, gems_per_hour: d.gems_per_hour === '' ? null : d.gems_per_hour } : '', maid_wage: e?.wage ? { formula: e.wage } : '', maid_bonus: e?.bonus ? { formula: e.bonus } : '', unpaid_days_to_leave: f });
  useEffect(() => { (async () => {
    const [a, b, c, d, e, f, g] = await Promise.all([get<Ranges>('level_stat_ranges'), get<number>('stamina_max'),
      get<{ full_minutes: string }>('stamina_regen').then((x) => x?.full_minutes), get<Train>('training_rules'), Promise.all([get<{ formula: string }>('maid_wage'), get<{ formula: string }>('maid_bonus')]).then(([w, b]) => ({ wage: w?.formula ?? '', bonus: b?.formula ?? '' })),
      get<number>('unpaid_days_to_leave'), get<number>('starting_maids')]);
    if (a) setRg(a); setSt({ max: b ?? '', regen: c ?? '' }); if (d && 'gain' in d) setTr({ ...d, max_per_level: { ...Object.fromEntries(LV.map((l) => [l, ''])), ...d.max_per_level }, gems_per_hour: d.gems_per_hour ?? '' }); setWage(e); setUnpaid(f ?? ''); setSm(g ?? null);
    setOrig(Object.fromEntries(Object.entries(now(a, b, c, d, e, f)).map(([k, v]) => [k, JSON.stringify(v)])));
  })(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {                                                 // the table follows the formula as it is typed
    if (!st.regen.trim()) { setRt(null); setRtErr(''); return; }
    const h = setTimeout(() => api<NonNullable<typeof rt>>(`/stamina-regen/preview?formula=${encodeURIComponent(st.regen)}`)
      .then((x) => { setRt(x); setRtErr(''); }).catch((e) => { setRt(null); setRtErr((e as Error).message); }), 300);
    return () => clearTimeout(h);
  }, [st.regen, st.max]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {                                                 // ④ wage / bonus / debt results follow the formulas as they are typed
    if (!wage.wage.trim() || !wage.bonus.trim()) { setPt(null); setPtErr(''); return; }
    const q = new URLSearchParams({ wage: wage.wage, bonus: wage.bonus }); if (unpaid !== '') q.set('days', String(unpaid));
    const h = setTimeout(() => api<NonNullable<typeof pt>>(`/pay/preview?${q}`).then((x) => { setPt(x); setPtErr(''); })
      .catch((e) => { setPt(null); setPtErr((e as Error).message); }), 300);
    return () => clearTimeout(h);
  }, [wage, unpaid]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {                                                 // ③ the results follow the formulas as they are typed
    if (!tr.fee.trim() || !tr.hours.trim() || !tr.gain.trim() || Object.values(tr.max_per_level).some((x) => x === '')) { setTt(null); setTtErr(''); return; }
    const rules = JSON.stringify({ ...tr, gems_per_hour: tr.gems_per_hour === '' ? null : tr.gems_per_hour });
    const h = setTimeout(() => api<TrTable>(`/training/preview?rules=${encodeURIComponent(rules)}`)
      .then((x) => { setTt(x); setTtErr(''); }).catch((e) => { setTt(null); setTtErr((e as Error).message); }), 300);
    return () => clearTimeout(h);
  }, [tr]);
  const save = async () => {                                         // only filled + changed settings, one PUT each
    const todo = Object.entries(now()).filter(([k, v]) => v != null && v !== '' && (typeof v !== 'object' || full(v)) && JSON.stringify(v) !== orig[k]);
    try { for (const [k, v] of todo) await api(`/settings/${k}`, { method: 'PUT', body: JSON.stringify({ value: v }) });
      setOrig({ ...orig, ...Object.fromEntries(todo.map(([k, v]) => [k, JSON.stringify(v)])) }); setMsg(t('saved', { n: todo.length })); }
    catch (e) { setMsg((e as Error).message); }                      // the server's check refused one: shown, the rest stay unsaved
  };

  const num = (v: string): N => (v === '' ? '' : Number(v));         // empty box = not set
  const ss = useSort(LV, (l, k) => k === 'lv' ? +l : k === 'grade' ? rg?.grades[l] ?? ''   // ① sorts by level, grade or any min/max
    : +(rg?.stats[k.split('.')[0]]?.[l]?.[+k.split('.')[1]] ?? 0));
  const setR = (s: string, l: string, j: number, v: number) => rg && setRg({ ...rg, stats: { ...rg.stats,   // one min (j 0) / max (j 1)
    [s]: { ...rg.stats[s], [l]: (rg.stats[s]?.[l] ?? [0, 0]).map((x, i) => (i === j ? v : x)) } } });
  const cap = (k: string) => <caption className="p-2 text-left font-medium">{t(k)}</caption>;   // a table's title
  const box = (v: N, on: (v: N) => void) => <input type="number" min={0} className={inp} value={v} onChange={(e) => on(num(e.target.value))} />;

  return <div className="space-y-4"><Breadcrumbs />
    <div className="flex items-center gap-3"><button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
      {msg && <span className="text-sm text-slate-600">{msg}</span>}</div>
    <div className="flex items-start gap-4"><div className="space-y-4">{/* tables left, the sums box right */}
      {rg && <table className="w-fit bg-white text-sm">{cap('ranges')}{/* ① 能力範圍 */}
        <thead><tr>{ss.th('lv', t('level'))}{ss.th('grade', t('grade'))}
          {STATS.flatMap((s) => [ss.th(`${s}.0`, `${t(`stat_${s}`)} ${t('min')}`), ss.th(`${s}.1`, `${t(`stat_${s}`)} ${t('max')}`)])}</tr></thead>
        <tbody>{ss.order.map((i) => { const l = LV[i]; return <tr key={l} className="border-t"><td className="p-2">Lv.{l}</td>
          <td className="p-1"><input className="w-12 rounded border px-2 py-1" value={rg.grades[l] ?? ''} onChange={(e) => setRg({ ...rg, grades: { ...rg.grades, [l]: e.target.value } })} /></td>
          {STATS.flatMap((s) => [0, 1].map((j) => <td key={s + j} className="p-1">
            <input type="number" min={0} className={inp} value={rg.stats[s]?.[l]?.[j] ?? 0} onChange={(e) => setR(s, l, j, +e.target.value)} /></td>))}</tr>; })}</tbody></table>}
      <table className="w-fit bg-white text-sm">{cap('stamina')}<tbody>{/* ② 體力 */}
        <tr className="border-t"><td className="p-2">{t('stamina_max')}</td><td className="p-1">{box(st.max, (v) => setSt({ ...st, max: v }))}</td></tr>
        <tr className="border-t"><td className="p-2">{t('stamina_regen')}</td><td className="p-1">
          <input className="w-72 rounded border px-2 py-1 font-mono" value={st.regen} onChange={(e) => setSt({ ...st, regen: e.target.value })} />
          <div className="mt-1 max-w-md text-xs text-slate-500">{t('regen_vars')}</div>{rtErr && <div className="text-xs text-rose-700">{rtErr}</div>}</td></tr></tbody></table>
      {rt && <table className="w-fit bg-white text-sm">{cap('regen_table')}{/* minutes to full, by level, from every 10 % of M; + per hour */}
        <thead><tr><th className="p-2">{t('level')}</th>{rt.T.map((x) => <th key={x} className="p-2 text-right">{t('regen_from', { t: x })}</th>)}<th className="p-2 text-right">{t('regen_per_hour')}</th></tr></thead>
        <tbody>{rt.rows.map((r) => <tr key={r.lv} className="border-t"><td className="p-2">Lv.{r.lv}</td>
          {r.minutes.map((m, i) => <td key={i} className="p-2 text-right font-mono">{t('minutes', { n: m })}</td>)}<td className="p-2 text-right font-mono">{r.per_hour ?? '–'}</td></tr>)}</tbody></table>}
      <table className="w-fit bg-white text-sm">{cap('training')}{/* ③ 訓練 (owner 12-05): formulas of Lv, max classes per level per stat */}
        <tbody>{(['fee', 'hours', 'gain'] as const).map((k) => <tr key={k} className="border-t"><td className="p-2">{t(`tr_${k}`)}</td>
          <td className="p-1"><input className="w-72 rounded border px-2 py-1 font-mono" value={tr[k]} onChange={(e) => setTr({ ...tr, [k]: e.target.value })} /></td></tr>)}
          <tr className="border-t"><td className="p-2">{t('tr_max')}</td><td className="p-1"><div className="flex gap-1">{LV.map((l) => <label key={l} className="text-xs">Lv.{l}
            <input type="number" min={0} className="ml-1 w-14 rounded border px-1 py-1 text-right" value={tr.max_per_level[l] ?? ''}
              onChange={(e) => setTr({ ...tr, max_per_level: { ...tr.max_per_level, [l]: num(e.target.value) } })} /></label>)}</div></td></tr>
          <tr className="border-t"><td className="p-2">{t('gems_per_hour')}</td><td className="p-1">{box(tr.gems_per_hour, (v) => setTr({ ...tr, gems_per_hour: v }))}</td></tr></tbody>
        <tfoot><tr><td colSpan={2} className="max-w-md p-2 text-xs text-slate-500">{t('tr_vars')}{ttErr && <div className="text-rose-700">{ttErr}</div>}</td></tr></tfoot></table>
      {tt && <table className="w-fit bg-white text-sm">{cap('tr_one')}{/* one class, per level; points for each random value */}
        <thead><tr><th className="p-2">{t('level')}</th><th className="p-2 text-right">{t('fee')}</th><th className="p-2 text-right">{t('hours')}</th>
          {(tt.random ?? [null]).map((r, i) => <th key={i} className="p-2 text-right">{r == null ? t('tr_points') : t('tr_rand', { r })}</th>)}<th className="p-2 text-right">{t('tr_avg')}</th></tr></thead>
        <tbody>{tt.rows.map((r) => <tr key={r.lv} className="border-t"><td className="p-2">Lv.{r.lv}</td><td className="p-2 text-right font-mono">{r.fee.toLocaleString()}</td>
          <td className="p-2 text-right font-mono">{r.hours}</td>{r.gains.map((g, i) => <td key={i} className="p-2 text-right font-mono">{g}</td>)}<td className="p-2 text-right font-mono">{r.avg}</td></tr>)}</tbody></table>}
      {tt && <table className="w-fit bg-white text-sm">{cap('tr_full')}{/* one stat, every class her level allows */}
        <thead><tr><th className="p-2">{t('level')}</th><th className="p-2 text-right">{t('tr_n')}</th><th className="p-2 text-right">{t('fee')}</th><th className="p-2 text-right">{t('hours')}</th>
          <th className="p-2 text-right">{t('tr_range')}</th><th className="p-2 text-right">{t('tr_avg')}</th></tr></thead>
        <tbody>{tt.rows.map((r) => <tr key={r.lv} className="border-t"><td className="p-2">Lv.{r.lv}</td><td className="p-2 text-right font-mono">{r.n}</td>
          <td className="p-2 text-right font-mono">{r.fee_n.toLocaleString()}</td><td className="p-2 text-right font-mono">{r.hours_n}</td>
          <td className="p-2 text-right font-mono">{r.min_n}～{r.max_n}</td><td className="p-2 text-right font-mono">{r.avg_n}</td></tr>)}</tbody>
        <tfoot className="font-bold"><tr className="border-t"><td className="p-2">{t('tr_total')}</td><td className="p-2 text-right font-mono">{tt.total.n}</td>
          <td className="p-2 text-right font-mono">{tt.total.fee.toLocaleString()}</td><td className="p-2 text-right font-mono">{tt.total.hours}</td>
          <td className="p-2 text-right font-mono">{tt.total.min}～{tt.total.max}</td><td className="p-2 text-right font-mono">{tt.total.avg}</td></tr>
          <tr className="border-t"><td className="p-2" colSpan={2}>{t('tr_all', { n: tt.stats })}</td><td className="p-2 text-right font-mono">{tt.all.fee.toLocaleString()}</td>
          <td className="p-2 text-right font-mono">{tt.all.hours}</td><td colSpan={2} /></tr></tfoot></table>}
      <table className="w-fit bg-white text-sm">{cap('wages')}{/* ④ 薪水 */}
        <tbody>{(['wage', 'bonus'] as const).map((k) => <tr key={k} className="border-t"><td className="p-2">{t(`pay_${k}`)}</td>
          <td className="p-1"><input className="w-72 rounded border px-2 py-1 font-mono" value={wage[k]} onChange={(e) => setWage({ ...wage, [k]: e.target.value })} /></td></tr>)}
          <tr className="border-t"><td className="p-2">{t('unpaid_days')}</td><td className="p-1">{box(unpaid, setUnpaid)}</td></tr></tbody>
        <tfoot><tr><td colSpan={2} className="max-w-md p-2 text-xs text-slate-500">{t('pay_vars')}{ptErr && <div className="text-rose-700">{ptErr}</div>}</td></tr></tfoot></table>
      {pt && <table className="w-fit bg-white text-sm">{cap('pay_table')}{/* ④ per level: wage, debt at n days, bonus by N */}
        <thead><tr><th className="p-2">{t('level')}</th><th className="p-2 text-right">{t('pay_wage_col')}</th>
          <th className="p-2 text-right">{t('pay_debt_col', { n: pt.days ?? '–' })}</th>{pt.ns.map((x) => <th key={x} className="p-2 text-right">{t('pay_bonus_col', { n: x })}</th>)}</tr></thead>
        <tbody>{pt.rows.map((r) => <tr key={r.lv} className="border-t"><td className="p-2">Lv.{r.lv}</td><td className="p-2 text-right font-mono">{r.wage.toLocaleString()}</td>
          <td className="p-2 text-right font-mono">{r.debt == null ? '–' : r.debt.toLocaleString()}</td>
          {r.bonus.map((b, i) => <td key={i} className="p-2 text-right font-mono">{b.toLocaleString()}</td>)}</tr>)}</tbody></table>}
    </div>
    {(() => { const n = (v: N) => (v === '' ? null : v);              // null = not set: the sum shows –
      const fullH = rt?.rows.length ? rt.rows[0].minutes[0] / 60 : null;   // owner 12-05: Lv.1 from 0 to full, hours (the formula table)
      const g = n(tr.gems_per_hour);                                 // gems per class hour
      const w1 = pt?.rows.length ? pt.rows[0].wage : null;           // Lv.1 wage a day (the wage formula)
      const f = (x: number | null, d = 0) => (x == null ? '–' : x.toLocaleString(undefined, { maximumFractionDigits: d }));
      return <table className="w-fit rounded border bg-white text-sm">{cap('sums')}<tbody>{/* the sums, live */}
        <tr className="border-t"><td className="p-2">{t('sum_full')}</td><td className="p-2 text-right font-mono">{f(fullH, 1)}</td></tr>
        {tt?.rows.map((r) => <tr key={r.lv} className="border-t">{/* skip one class with gems (owner 12-05: a class per level) */}
          <td className="p-2">{t('sum_skip', { lv: r.lv })}</td>
          <td className="p-2 text-right font-mono">{f(g != null ? g * Math.ceil(r.hours) : null)}</td></tr>)}
        <tr className="border-t"><td className="p-2">{t('sum_wages5', { n: sm ?? '–' })}</td>
          <td className="p-2 text-right font-mono">{f(w1 != null && sm != null ? sm * w1 : null)}</td></tr>{/* starting_maids x Lv.1 */}
      </tbody></table>; })()}
  </div></div>;
}
