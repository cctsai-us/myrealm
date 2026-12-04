'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › NPC (owner 12-03): ① where NPC characters' stats come from (setting npc_stat_rules: era.json or the rule,
// option A = drawn within level_stat_ranges) with a comparison table; ② NPC players (setting npc_rules): their chances,
// head start and the pause / resume switch. Only the SIM uses these for now. Saves through PUT /admin/settings/{key}.
import { useEffect, useState } from 'react';                         // form state, load once
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › NPC

const KINDS = ['rift', 'fig', 'starter'] as const;                   // controller/npc_stats.py KINDS
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const ACTS = ['spin', 'sortie', 'raid', 'hire', 'train'] as const;   // npc_rules.p (controller/npc.py tick)
type StatRules = Partial<Record<(typeof KINDS)[number], 'json' | 'rule'>>;
type Pause = { measure?: string; pause_ahead_pct?: number; resume_ahead_pct?: number };
type NpcRules = { on?: boolean; tick_minutes?: number; start_coins?: number; era?: string; p?: Record<string, number>;
                  p_accept?: number; head_start_days?: number; pause?: Pause };
type Cmp = { ranges: Record<string, Record<string, number[]>>; stamina_max: number | null;
             kinds: Record<string, Record<string, { n: number; mean: Record<string, number> }>> };   // GET /admin/npc/stats
const inp = 'rounded border px-2 py-1 w-24';                         // one look for every input
const num = (v: string) => (v === '' ? undefined : Number(v));       // empty box = not set

export default function NpcRulesPage() {
  const t = useTranslations('npc_rules');                            // this page's labels
  const ts = useTranslations('battle');                              // stat names (strength …), as on 對戰
  const [sr, setSr] = useState<StatRules>({});                       // npc_stat_rules
  const [rr, setRr] = useState<NpcRules>({});                        // npc_rules
  const [cmp, setCmp] = useState<Cmp | null>(null);                  // the comparison table
  const [eras, setEras] = useState<{ code: string; name: Record<string, string> }[]>([]);   // 開局時代 choices
  const [msg, setMsg] = useState('');                                // save result / the server's reason
  useEffect(() => {
    api<{ value: StatRules }>('/settings/npc_stat_rules').then((r) => setSr(r.value ?? {})).catch(() => setSr({}));   // 404 = not set
    api<{ value: NpcRules }>('/settings/npc_rules').then((r) => setRr(r.value ?? {})).catch(() => setRr({}));
    api<Cmp>('/npc/stats').then(setCmp).catch((e) => setMsg((e as Error).message));
    api<{ code: string; name: Record<string, string> }[]>('/eras').then(setEras).catch(() => {});
  }, []);
  const put = (key: string, value: unknown) => api(`/settings/${key}`, { method: 'PUT', body: JSON.stringify({ value }) })
    .then(() => setMsg(t('saved'))).catch((e) => setMsg((e as Error).message));   // npc_stats.check refused: its reason
  const pz = rr.pause ?? {};
  const range = (k: string, lv: string) => (k === 'stamina' && !cmp?.ranges[k] ? `${cmp?.stamina_max ?? '–'}`
    : (cmp?.ranges[k]?.[lv] ?? []).join('–') || '–');                // the rule's range (stamina: stamina_max)

  return <div className="space-y-6"><Breadcrumbs />
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    <section className="space-y-2">{/* ① stats source + comparison */}
      <h2 className="font-semibold">{t('stat_source')}</h2>
      <div className="flex gap-4">{KINDS.map((k) => <label key={k} className="flex items-center gap-2">{t(`kind_${k}`)}
        <select className="rounded border px-2 py-1" value={sr[k] ?? 'json'} onChange={(e) => setSr({ ...sr, [k]: e.target.value as 'json' | 'rule' })}>
          <option value="json">{t('src_json')}</option><option value="rule">{t('src_rule')}</option></select></label>)}
        <button onClick={() => put('npc_stat_rules', sr)} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button></div>
      <table className="w-fit rounded border bg-white text-sm"><thead><tr><th className="p-2 text-left">{t('kind')}</th><th className="p-2">Lv</th><th className="p-2">{t('n')}</th>
        {STATS.map((s) => <th key={s} className="p-2">{ts(s)}<div className="text-xs font-normal text-slate-500">{t('json_mean')} / {t('rule_range')}</div></th>)}</tr></thead>
        <tbody>{KINDS.flatMap((k) => Object.entries(cmp?.kinds[k] ?? {}).map(([lv, x]) => <tr key={k + lv} className="border-t">
          <td className="p-2">{t(`kind_${k}`)}</td><td className="p-2 text-center">{lv}</td><td className="p-2 text-right">{x.n}</td>
          {STATS.map((s) => <td key={s} className="p-2 text-right font-mono">{x.mean[s].toFixed(1)} / {range(s, lv)}</td>)}</tr>))}</tbody></table>
    </section>
    <section className="space-y-2">{/* ② NPC players */}
      <h2 className="font-semibold">{t('players')}</h2>
      <p className="text-xs text-slate-500">{t('players_help')}</p>
      <label className="flex items-center gap-3"><span className="w-40">{t('on')}</span><input type="checkbox" checked={!!rr.on} onChange={(e) => setRr({ ...rr, on: e.target.checked })} /></label>
      {(['tick_minutes', 'start_coins', 'head_start_days', 'p_accept'] as const).map((k) => <label key={k} className="flex items-center gap-3">
        <span className="w-40">{t(k)}</span><input className={inp} type="number" step="any" value={rr[k] ?? ''} onChange={(e) => setRr({ ...rr, [k]: num(e.target.value) })} /></label>)}
      <label className="flex items-center gap-3"><span className="w-40">{t('era')}</span>
        <select className="rounded border px-2 py-1" value={rr.era ?? ''} onChange={(e) => setRr({ ...rr, era: e.target.value })}>
          <option value="">–</option>{eras.map((e) => <option key={e.code} value={e.code}>{e.name.zh ?? e.code}</option>)}</select></label>
      <div className="flex flex-wrap items-center gap-3"><span className="w-40">{t('p')}</span>{ACTS.map((a) => <label key={a} className="flex items-center gap-1">{t(`act_${a}`)}
        <input className={inp} type="number" step="any" min={0} max={1} value={rr.p?.[a] ?? ''} onChange={(e) => setRr({ ...rr, p: { ...(rr.p ?? {}), [a]: num(e.target.value) as number } })} /></label>)}</div>
      <div className="flex flex-wrap items-center gap-3"><span className="w-40">{t('pause')}</span>
        <select className="rounded border px-2 py-1" value={pz.measure ?? ''} onChange={(e) => setRr({ ...rr, pause: { ...pz, measure: e.target.value } })}>
          <option value="">{t('pause_off')}</option><option value="maid_level">{t('m_maid_level')}</option><option value="coin">{t('m_coin')}</option></select>
        {(['pause_ahead_pct', 'resume_ahead_pct'] as const).map((k) => <label key={k} className="flex items-center gap-1">{t(k)}
          <input className={inp} type="number" step="any" value={pz[k] ?? ''} onChange={(e) => setRr({ ...rr, pause: { ...pz, [k]: num(e.target.value) } })} />%</label>)}</div>
      <button onClick={() => put('npc_rules', { ...rr, pause: pz.measure ? pz : undefined })} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
    </section>
  </div>;
}
