'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › 角色屬性 (owner 12-03): stat ranges by level, stamina, training, wages; edit, see the sums, 儲存 writes.
import { useEffect, useState } from 'react';                         // form state, load once
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › 角色屬性
import { useSort } from '@/lib/useSort';                             // click a header to sort

const LV = ['1', '2', '3', '4', '5'];                                // levels, as the settings key them
const STATS = ['strength', 'intelligence', 'endurance'] as const;    // the ranged stats (level_stat_ranges.stats)
type N = number | '';                                                // '' = not set yet (left empty, never saved)
type Ranges = { stats: Record<string, Record<string, number[]>>; grades: Record<string, string> };
type Train = { levels: Record<string, { fee: N; hours: N }>; gems_per_hour: N };   // maid_life.py:153-176 reads this
const inp = 'rounded border px-2 py-1 w-24 text-right';              // one look for every number box

export default function StatsRules() {
  const t = useTranslations('stats');                                // this page's labels
  const [rg, setRg] = useState<Ranges | null>(null);                 // ① level_stat_ranges
  const [st, setSt] = useState<{ max: N; regen: N }>({ max: '', regen: '' });   // ② stamina_max, stamina_regen_per_hour
  const [tr, setTr] = useState<Train>({ levels: Object.fromEntries(LV.slice(0, 4).map((l) => [l, { fee: '', hours: '' }])), gems_per_hour: '' });   // ③
  const [wage, setWage] = useState<Record<string, N>>(Object.fromEntries(LV.map((l) => [l, ''])));   // ④ maid_wage_by_level
  const [unpaid, setUnpaid] = useState<N>('');                       // ④ unpaid_days_to_leave
  const [sm, setSm] = useState<number | null>(null);                 // starting_maids (read only: the sums box)
  const [orig, setOrig] = useState<Record<string, string>>({});      // what was loaded, to save only what changed
  const [msg, setMsg] = useState('');                                // last result / the server's reason

  const get = <T,>(k: string) => api<{ value: T }>(`/settings/${k}`).then((r) => r.value).catch(() => undefined);   // 404 = not set
  const full = (o: object): boolean => Object.values(o).every((v) => v !== '' && (typeof v !== 'object' || v === null || full(v)));   // nothing left empty
  const now = (a: Ranges | null | undefined = rg, b: N | undefined = st.max, c: N | undefined = st.regen, d: Train | undefined = tr,
               e: object | undefined = wage, f: N | undefined = unpaid) => ({
    level_stat_ranges: a, stamina_max: b, stamina_regen_per_hour: c, training_rules: d, maid_wage_by_level: e, unpaid_days_to_leave: f });
  useEffect(() => { (async () => {
    const [a, b, c, d, e, f, g] = await Promise.all([get<Ranges>('level_stat_ranges'), get<number>('stamina_max'),
      get<number>('stamina_regen_per_hour'), get<Train>('training_rules'), get<Record<string, number>>('maid_wage_by_level'),
      get<number>('unpaid_days_to_leave'), get<number>('starting_maids')]);
    if (a) setRg(a); setSt({ max: b ?? '', regen: c ?? '' }); if (d) setTr(d); if (e) setWage((w) => ({ ...w, ...e })); setUnpaid(f ?? ''); setSm(g ?? null);
    setOrig(Object.fromEntries(Object.entries(now(a, b, c, d, e, f)).map(([k, v]) => [k, JSON.stringify(v)])));
  })(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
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
        <tr className="border-t"><td className="p-2">{t('stamina_regen')}</td><td className="p-1">{box(st.regen, (v) => setSt({ ...st, regen: v }))}</td></tr></tbody></table>
      <table className="w-fit bg-white text-sm">{cap('training')}{/* ③ 訓練: Lv.n -> n+1 */}
        <thead><tr><th className="p-2">{t('step')}</th><th className="p-2">{t('fee')}</th><th className="p-2">{t('hours')}</th></tr></thead>
        <tbody>{Object.entries(tr.levels).map(([l, x]) => <tr key={l} className="border-t"><td className="p-2">Lv.{l} → {+l + 1}</td>
          <td className="p-1">{box(x.fee, (v) => setTr({ ...tr, levels: { ...tr.levels, [l]: { ...x, fee: v } } }))}</td>
          <td className="p-1">{box(x.hours, (v) => setTr({ ...tr, levels: { ...tr.levels, [l]: { ...x, hours: v } } }))}</td></tr>)}</tbody>
        <tfoot><tr className="border-t"><td className="p-2">{t('gems_per_hour')}</td><td className="p-1">{box(tr.gems_per_hour, (v) => setTr({ ...tr, gems_per_hour: v }))}</td></tr></tfoot></table>
      <table className="w-fit bg-white text-sm">{cap('wages')}{/* ④ 薪水 */}
        <tbody>{LV.map((l) => <tr key={l} className="border-t"><td className="p-2">Lv.{l}</td><td className="p-1">{box(wage[l], (v) => setWage({ ...wage, [l]: v }))}</td></tr>)}</tbody>
        <tfoot><tr className="border-t"><td className="p-2">{t('unpaid_days')}</td><td className="p-1">{box(unpaid, setUnpaid)}</td></tr></tfoot></table>
    </div>
    {(() => { const n = (v: N) => (v === '' ? null : v);              // null = not set: the sum shows –
      const fullH = n(st.max) != null && n(st.regen) ? (st.max as number) / (st.regen as number) : null;   // 0 -> full, hours
      const g = n(tr.gems_per_hour);                                 // gems per class hour
      const w1 = n(wage['1']);                                       // Lv.1 wage a day
      const f = (x: number | null, d = 0) => (x == null ? '–' : x.toLocaleString(undefined, { maximumFractionDigits: d }));
      return <table className="w-fit rounded border bg-white text-sm">{cap('sums')}<tbody>{/* the sums, live */}
        <tr className="border-t"><td className="p-2">{t('sum_full')}</td><td className="p-2 text-right font-mono">{f(fullH, 1)}</td></tr>
        {Object.entries(tr.levels).map(([l, x]) => <tr key={l} className="border-t">{/* skip a class with gems */}
          <td className="p-2">{t('sum_skip', { from: l, to: +l + 1 })}</td>
          <td className="p-2 text-right font-mono">{f(g != null && n(x.hours) != null ? g * (x.hours as number) : null)}</td></tr>)}
        <tr className="border-t"><td className="p-2">{t('sum_wages5', { n: sm ?? '–' })}</td>
          <td className="p-2 text-right font-mono">{f(w1 != null && sm != null ? sm * w1 : null)}</td></tr>{/* starting_maids x Lv.1 */}
      </tbody></table>; })()}
  </div></div>;
}
