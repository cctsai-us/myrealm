'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › 費用 (owner 12-03): one fee formula per activity (setting activity_rules), the grids they give (POST
// /admin/fees/preview, nothing saved), the rewards and raid rules (moved from 對戰), gem skip + claim deadline (read only).
import Link from 'next/link';                                         // to 對戰 for battle_rules
import { useEffect, useState } from 'react';                         // form state, load once, live grids
import { useLocale, useTranslations } from 'next-intl';              // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › 費用
import RewardsEditor from '@/components/rules/RewardsEditor';        // ③ battle_rewards (moved from 對戰; owner 12-05: into the Attack section)
import AttackEditor from '@/components/rules/AttackEditor';          // owner 12-05: Attack fee X x Y and payout odds, top of the page
import RaidEditor from '@/components/rules/RaidEditor';              // ④ raid_rules (moved from 對戰)
import { getRule, putRule } from '@/components/rules/eraRule';      // owner 12-05: rules by era (era.json rules)

const KINDS = ['event', 'attack', 'raid'] as const;                  // the activities that cost coins (controller/fees.py KINDS)
type Rules = Partial<Record<(typeof KINDS)[number], { fee?: string }>>;   // activity_rules
const inp = 'rounded border px-2 py-1';                              // one look for every input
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
  const [shared, setShared] = useState(false);                       // owner 12-05: 經費公式 not set for this era (the shared value shown)
  useEffect(() => { setMsg(''); if (code) getRule<Rules>(code, 'activity_rules').then((r) => { setRules(r.value ?? {}); setShared(r.shared); }).catch((e) => setMsg((e as Error).message)); }, [code]);   // this era's 經費公式

  useEffect(() => {                                                  // what is saved now
    api<{ value: { stats: Record<string, Record<string, number[]>> } }>('/settings/level_stat_ranges')
      .then((r) => setLvs(Object.keys(r.value.stats.strength).sort((a, b) => +a - +b))).catch(() => {});
    api<{ value: typeof br }>('/settings/battle_rules').then((r) => setBr(r.value)).catch(() => {});
    api<EraFee[]>('/fees/eras').then((r) => { setEf(r);                // ①, and F starts at the mean of every published event's fee
      const n = r.reduce((a, x) => a + x.n, 0); if (n) setF(Math.round(r.reduce((a, x) => a + (x.avg ?? 0) * x.n, 0) / n)); }).catch(() => {});
  }, []);
  useEffect(() => {                                                  // typed -> grids 0.3 s later
    const h = setTimeout(() => api<Record<string, (number | null)[][]>>('/fees/preview', { method: 'POST', body: JSON.stringify({
      rules, era: code, my_level: myLv, F, estates: estates.split(',').map((x) => +x.trim()).filter((x) => x > 0) }) })
      .then((g) => { setGrids(g); setErr(''); }).catch((e) => setErr((e as Error).message)), 300);
    return () => clearTimeout(h);                                    // typing again restarts the wait
  }, [rules, code, myLv, F, estates]);
  const save = () => putRule(code, 'activity_rules', Object.fromEntries(
      KINDS.filter((k) => rules[k]?.fee?.trim()).map((k) => [k, { fee: rules[k]!.fee!.trim() }])))   // owner 12-05: this era's 經費公式; empty formulas left out
    .then(() => { setMsg(t('saved')); setShared(false); }).catch((e) => setMsg((e as Error).message));   // fees.check refused it: its reason
  const rows = estates.split(',').map((x) => x.trim()).filter(Boolean); // the grid's row labels

  return <div className="space-y-6"><Breadcrumbs />
    <section className="space-y-2">{/* owner 12-05: only the era picker on top (every rule on this page is by era) */}
      <select className={inp} value={code} onChange={(e) => setCode(e.target.value)}>
        <option value="">{t('pick_era')}</option>{ef.map((x) => <option key={x.code} value={x.code}>{x.name[lang] || x.name.zh || x.code}</option>)}</select>
    </section>
    {!code ? <p className="rounded bg-amber-50 p-3 text-sm text-amber-800">{t('pick_era_first')}</p> : <>{/* owner 12-05: every rule below is this era's */}
    <section className="space-y-2">{/* ② the formulas (owner 12-05: right under the era picker) */}
      <h2 className="font-semibold">{t('formulas')}</h2>
      <p className="text-xs text-slate-500">{t('vars')}</p>{/* S I E T fS fI fE fT L F, and "empty = as before" */}
      {shared && <p className="text-sm text-amber-700">{t('shared')}</p>}
      {KINDS.map((k) => <label key={k} className="flex items-center gap-3"><span className="w-20">{t(`kind_${k}`)}</span>
        <input className={`${inp} w-[36rem] font-mono`} value={rules[k]?.fee ?? ''} onChange={(e) => setRules({ ...rules, [k]: { fee: e.target.value } })} /></label>)}
      <div className="flex items-center gap-3"><button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
        {msg && <span className="text-sm text-slate-600">{msg}</span>}</div>
    </section>
    <section className="space-y-3 rounded border p-3"><h2 className="text-lg font-semibold">{t('attack')}</h2>{/* owner 12-05: Attack first */}
      <AttackEditor era={code} />
      <h3 className="font-semibold">{t('rewards')}</h3><RewardsEditor era={code} />{/* owner 12-05: 出擊獎勵 moved into Attack */}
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
    <section className="space-y-2"><h2 className="font-semibold">{t('raid')}</h2><RaidEditor era={code} /></section>{/* ④ */}
    </>}
    <section className="space-y-1 text-sm">{/* ⑤ read only: battle_rules is saved whole on 對戰 */}
      <h2 className="font-semibold">{t('battle_side')}</h2>
      <div>{t('skip_gems')}：<b>{br.skip_gems_per_min ?? '–'}</b>　{t('claim')}：<b>{br.claim_minutes ?? '–'}</b>
        <Link href={`/${locale}/battle`} className="ml-3 text-blue-700 underline">{t('edit_on_battle')}</Link></div>
    </section>
  </div>;
}
