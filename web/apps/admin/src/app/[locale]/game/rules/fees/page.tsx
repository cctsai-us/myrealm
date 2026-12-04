'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › 費用 (owner 12-03): one fee formula per activity (setting activity_rules), the grids they give (POST
// /admin/fees/preview, nothing saved), the rewards and raid rules (moved from 對戰), gem skip + claim deadline (read only).
import Link from 'next/link';                                         // to 對戰 for battle_rules
import { useEffect, useState } from 'react';                         // form state, load once, live grids
import { useLocale, useTranslations } from 'next-intl';              // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › 費用
import RewardsEditor from '@/components/rules/RewardsEditor';        // ③ battle_rewards (moved from 對戰)
import RaidEditor from '@/components/rules/RaidEditor';              // ④ raid_rules (moved from 對戰)
import { useSort } from '@/lib/useSort';                           // ① sortable

const KINDS = ['event', 'attack', 'raid'] as const;                  // the activities that cost coins (controller/fees.py KINDS)
type Rules = Partial<Record<(typeof KINDS)[number], { fee?: string }>>;   // activity_rules
const inp = 'rounded border px-2 py-1';                              // one look for every input
type Ev = { site: Record<string, string>; id: string; title: Record<string, string>; status: string | null; mission_fee: number | null; sim_fee: number | null };   // GET /admin/fees/eras/{code}
type EraFee = { code: string; name: Record<string, string>; n: number; min: number | null; avg: number | null; max: number | null };   // GET /admin/fees/eras

export default function FeesRules() {
  const t = useTranslations('fees');                                 // this page's labels
  const locale = useLocale();                                        // the link to 對戰
  const [rules, setRules] = useState<Rules>({});                     // activity_rules (empty = not set)
  const [myLv, setMyLv] = useState('1');                             // grid: my maid's level (not saved)
  const [F, setF] = useState(0);                                     // grid: the event fee F to try (not saved)
  const [estates, setEstates] = useState('1,2,3,4,5');               // grid rows: estate levels to try (estates not built yet; not saved)
  const [grids, setGrids] = useState<Record<string, (number | null)[][]>>({});   // the preview's answer
  const [lvs, setLvs] = useState<string[]>([]);                      // levels (level_stat_ranges keys): grid columns + my-level choices
  const [br, setBr] = useState<{ skip_gems_per_min?: number; claim_minutes?: number }>({});   // ⑤ read only (battle_rules lives on 對戰)
  const [msg, setMsg] = useState(''); const [err, setErr] = useState('');   // save result / why the draft cannot be counted
  const [ef, setEf] = useState<EraFee[]>([]);                        // every era (the dropdown) + its fee summary (F's default; table hidden, owner 12-03)
  const lang = locale.replace('-', '_').toLowerCase();               // zh-TW -> zh_tw (era names)
  const [code, setCode] = useState('');                              // the era picked in the dropdown
  const [evs, setEvs] = useState<Ev[]>([]);                          // its events as loaded (saved values)
  const [draft, setDraft] = useState<Record<string, string>>({});    // event id -> SIM fee typed (not saved yet)
  const [emsg, setEmsg] = useState('');                              // the era table's save result
  const vs = useSort(evs, (x, k) => k === 'fee' ? (x.mission_fee ?? -1) : k === 'sim' ? (simOf(x) ?? -1) : k === 'site' ? (x.site[lang] ?? '') : k === 'status' ? (x.status ?? '') : (x.title[lang] ?? ''));
  const loadEvs = (c: string) => { setDraft({}); setEmsg(''); if (c) api<Ev[]>(`/fees/eras/${c}`).then(setEvs).catch((e) => setEmsg((e as Error).message)); else setEvs([]); };
  const simOf = (e: Ev) => (draft[e.id] !== undefined && draft[e.id] !== '' ? Number(draft[e.id]) : (e.sim_fee ?? e.mission_fee));   // the fee the SIM will use
  const changed = evs.filter((e) => simOf(e) !== (e.sim_fee ?? e.mission_fee));   // typed and different from what the SIM uses now
  const putOv = async (era: Record<string, number> | null) => {      // owner 12-03: SIM-only fees (setting econ_fee_overrides), never era.json
    const all = await api<{ value: Record<string, Record<string, number>> }>('/settings/econ_fee_overrides').then((r) => r.value ?? {})
      .catch((e: Error) => { if (e.message.includes('econ_fee_overrides')) return {}; throw e; });   // 404 (not set yet) = empty; other errors stop the save. read now: other eras kept
    const v: Record<string, Record<string, number>> = { ...all }; if (era && Object.keys(era).length) v[code] = era; else delete v[code];
    await api('/settings/econ_fee_overrides', { method: 'PUT', body: JSON.stringify({ value: v }) });
  };
  const saveEvs = async () => {                                      // this era's SIM fees: only those different from era.json are kept
    try {
      await putOv(Object.fromEntries(evs.filter((e) => simOf(e) != null && simOf(e) !== e.mission_fee).map((e) => [e.id, simOf(e) as number])));
      setEmsg(t('saved_n', { n: changed.length })); loadEvs(code);   // read back what is stored
    } catch (e) { setEmsg((e as Error).message); }
  };
  const clearEvs = () => putOv(null).then(() => { setEmsg(t('cleared')); loadEvs(code); }).catch((e) => setEmsg((e as Error).message));   // back to era.json

  useEffect(() => {                                                  // what is saved now
    api<{ value: Rules }>('/settings/activity_rules').then((r) => setRules(r.value ?? {})).catch(() => setRules({}));   // 404 = not set
    api<{ value: { stats: Record<string, Record<string, number[]>> } }>('/settings/level_stat_ranges')
      .then((r) => setLvs(Object.keys(r.value.stats.strength).sort((a, b) => +a - +b))).catch(() => {});
    api<{ value: typeof br }>('/settings/battle_rules').then((r) => setBr(r.value)).catch(() => {});
    api<EraFee[]>('/fees/eras').then((r) => { setEf(r);                // ①, and F starts at the mean of every published event's fee
      const n = r.reduce((a, x) => a + x.n, 0); if (n) setF(Math.round(r.reduce((a, x) => a + (x.avg ?? 0) * x.n, 0) / n)); }).catch(() => {});
  }, []);
  useEffect(() => {                                                  // typed -> grids 0.3 s later
    const h = setTimeout(() => api<Record<string, (number | null)[][]>>('/fees/preview', { method: 'POST', body: JSON.stringify({
      rules, my_level: myLv, F, estates: estates.split(',').map((x) => +x.trim()).filter((x) => x > 0) }) })
      .then((g) => { setGrids(g); setErr(''); }).catch((e) => setErr((e as Error).message)), 300);
    return () => clearTimeout(h);                                    // typing again restarts the wait
  }, [rules, myLv, F, estates]);
  const save = () => api('/settings/activity_rules', { method: 'PUT', body: JSON.stringify({ value: Object.fromEntries(
      KINDS.filter((k) => rules[k]?.fee?.trim()).map((k) => [k, { fee: rules[k]!.fee!.trim() }])) }) })   // empty formulas are left out
    .then(() => setMsg(t('saved'))).catch((e) => setMsg((e as Error).message));   // fees.check refused it: its reason
  const rows = estates.split(',').map((x) => x.trim()).filter(Boolean); // the grid's row labels

  return <div className="space-y-6"><Breadcrumbs />
    <section className="space-y-2">{/* ①b one era's events: SIM-only fees by era (owner 12-03), era.json never written */}
      <h2 className="font-semibold">{t('by_era')}</h2>
      <div className="flex items-center gap-3"><select className={inp} value={code} onChange={(e) => { setCode(e.target.value); loadEvs(e.target.value); }}>
        <option value="">{t('pick_era')}</option>{ef.map((x) => <option key={x.code} value={x.code}>{x.name[lang] || x.name.zh || x.code}</option>)}</select>
        {code && <button onClick={saveEvs} disabled={!changed.length} className="rounded bg-slate-800 px-4 py-1 text-white disabled:opacity-40">{t('save_fees', { n: changed.length })}</button>}
        {code && evs.some((e) => e.sim_fee != null) && <button onClick={clearEvs} className="rounded border px-3 py-1">{t('clear_sim')}</button>}
        {emsg && <span className="text-sm text-slate-600">{emsg}</span>}</div>
      {code && <table className="w-fit rounded border bg-white text-sm"><thead><tr>{vs.th('site', t('site'))}{vs.th('title', t('event'))}{vs.th('status', t('status'))}{vs.th('fee', t('fee_json'))}{vs.th('sim', t('fee_sim'))}</tr></thead>
        <tbody>{vs.order.map((i) => { const e = evs[i]; const sim = simOf(e); return <tr key={e.id} className="border-t"><td className="p-2">{e.site[lang] ?? ''}</td><td className="p-2">{e.title[lang] ?? ''}</td>
          <td className="p-2">{e.status ?? '–'}</td><td className="p-2 text-right font-mono">{e.mission_fee?.toLocaleString() ?? '–'}</td>
          <td className="p-2"><input type="number" min={0} className={`${inp} w-28 text-right font-mono ${sim !== e.mission_fee ? 'bg-amber-100' : ''}`} value={draft[e.id] ?? (sim ?? '')}
            onChange={(x) => setDraft({ ...draft, [e.id]: x.target.value })} /></td></tr>; })}</tbody></table>}
    </section>
    <section className="space-y-2">{/* ② the formulas */}
      <h2 className="font-semibold">{t('formulas')}</h2>
      <p className="text-xs text-slate-500">{t('vars')}</p>{/* S I E T fS fI fE fT L F, and "empty = as before" */}
      {KINDS.map((k) => <label key={k} className="flex items-center gap-3"><span className="w-20">{t(`kind_${k}`)}</span>
        <input className={`${inp} w-[36rem] font-mono`} value={rules[k]?.fee ?? ''} onChange={(e) => setRules({ ...rules, [k]: { fee: e.target.value } })} /></label>)}
      <div className="flex items-center gap-3"><button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
        {msg && <span className="text-sm text-slate-600">{msg}</span>}</div>
    </section>
    <section className="space-y-2">{/* the grids: rows = estate level, columns = foe level */}
      <h2 className="font-semibold">{t('grids')}</h2>
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <label>{t('my_level')} <select className={inp} value={myLv} onChange={(e) => setMyLv(e.target.value)}>{lvs.map((l) => <option key={l} value={l}>Lv.{l}</option>)}</select></label>
        <label>F <input type="number" min={0} className={`${inp} w-28`} value={F} onChange={(e) => setF(+e.target.value)} /></label>
        <label>{t('estates')} <input className={`${inp} w-32`} value={estates} onChange={(e) => setEstates(e.target.value)} /></label></div>
      {err && <div className="rounded bg-rose-50 p-2 text-sm text-rose-700">{err}</div>}{/* draft refused: old grids */}
      <div className="flex flex-wrap gap-4">{KINDS.map((k) => <table key={k} className="w-fit rounded border bg-white text-sm">
        <caption className="p-2 text-left font-medium">{t(`kind_${k}`)}</caption>
        <thead><tr><th className="p-2 text-left">{t('estate_foe')}</th>{lvs.map((l) => <th key={l} className="p-2">Lv.{l}</th>)}</tr></thead>
        <tbody>{(grids[k] ?? []).map((r, i) => <tr key={i} className="border-t"><td className="p-2">Lv.{rows[i]}</td>
          {r.map((v, j) => <td key={j} className="p-2 text-right font-mono">{v == null ? '–' : v.toLocaleString()}</td>)}</tr>)}</tbody></table>)}</div>
    </section>
    <section className="space-y-2"><h2 className="font-semibold">{t('rewards')}</h2><RewardsEditor /></section>{/* ③ */}
    <section className="space-y-2"><h2 className="font-semibold">{t('raid')}</h2><RaidEditor /></section>{/* ④ */}
    <section className="space-y-1 text-sm">{/* ⑤ read only: battle_rules is saved whole on 對戰 */}
      <h2 className="font-semibold">{t('battle_side')}</h2>
      <div>{t('skip_gems')}：<b>{br.skip_gems_per_min ?? '–'}</b>　{t('claim')}：<b>{br.claim_minutes ?? '–'}</b>
        <Link href={`/${locale}/battle`} className="ml-3 text-blue-700 underline">{t('edit_on_battle')}</Link></div>
    </section>
  </div>;
}
