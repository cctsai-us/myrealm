'use client';                                                        // state + clicks in the browser
// 搜寶 rules (setting raid_rules) + the formula tester, moved from 對戰's Raid tab to 遊戲 › 規則 › 費用 (owner 12-03); labels battle.*.
import { useEffect, useState } from 'react';                         // the setting, load once
import { useTranslations } from 'next-intl';                         // battle.* labels (unchanged)
import { api } from '@/lib/api';                                     // settings + POST /admin/raid/test
import { getRule, putRule } from './eraRule';                         // owner 12-05: this era's era.json rules

type Rules = Record<string, number>;
type Raid = { [k: string]: number | string | Record<string, number> | undefined; formula?: string; victim_weights?: Record<string, number> };
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const RAID = ['minutes', 'cooldown_hours', 'min_coins', 'defense'] as const;   // setting raid_rules (owner 12-02: + formula, victim_weights.friend)
const inp = 'rounded border px-2 py-1 w-24';                         // as on 對戰

export default function RaidEditor({ era }: { era: string }) {     // owner 12-05: this era's raid_rules
  const t = useTranslations('battle');                               // the same 4-language labels as before the move
  const [raid, setRaid] = useState<Raid | null>(null);               // 搜寶 rules (numbers + formula + weights)
  const [rs, setRs] = useState<Rules>({ strength: 60, intelligence: 50, endurance: 40, stamina: 80 });   // the tester's maid (as on 對戰)
  const [cap] = useState<Rules>({ strength: 100, intelligence: 100, endurance: 100, stamina: 100 });      // her caps (對戰 模擬 A max default)
  const [rc, setRc] = useState(100000);                              // the tester's victim wallet
  const [took, setTook] = useState<number | null>(null);             // coins the formula takes
  const [msg, setMsg] = useState('');                                // last result / the server's reason
  const [shared, setShared] = useState(false);                       // not set for this era: the shared value shown
  useEffect(() => { getRule<Raid>(era, 'raid_rules').then((r) => { setRaid(r.value ?? {}); setShared(r.shared); }).catch((e) => setMsg(e.message)); }, [era]);
  const save = () => putRule(era, 'raid_rules', Object.fromEntries(Object.entries(raid ?? {}).filter(([k]) => ['formula', 'victim_weights', ...RAID].includes(k))))
    .then(() => { setMsg(t('saved')); setShared(false); }).catch((e) => setMsg(e.message));   // owner 12-02: the old keys are dropped
  const raidTest = () => api<{ take: number }>('/raid/test', { method: 'POST', headers: { 'Content-Type': 'application/json' },   // the formula typed here (not saved)
    body: JSON.stringify({ stats: Object.fromEntries(STATS.map((k) => [k, { value: rs[k], max: cap[k] }])), coins: rc, rules: raid }) })
    .then((r) => setTook(r.take)).catch((e) => setMsg(e.message));
  if (!raid) return null;
  return <section className="space-y-2">
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    {shared && <div className="text-sm text-amber-700">{t('shared')}</div>}
    {RAID.map((k) => <label key={k} className="flex items-center gap-3">
      <span className="w-48">{t(`raid_${k}`)}</span>
      <input className={inp} type="number" step="any" value={(raid[k] as number | undefined) ?? ''} onChange={(e) => setRaid({ ...raid, [k]: Number(e.target.value) })} />
      <span className="text-xs text-slate-500">{t(`raid_${k}_help`)}</span></label>)}
    <label className="flex items-center gap-3"><span className="w-48">{t('raid_friend_weight')}</span>
      <input className={inp} type="number" step="any" value={raid.victim_weights?.friend ?? ''} onChange={(e) => setRaid({ ...raid, victim_weights: { ...(raid.victim_weights ?? {}), friend: Number(e.target.value) } })} />
      <span className="text-xs text-slate-500">{t('raid_friend_weight_help')}</span></label>
    <label className="flex items-center gap-3"><span className="w-48">{t('raid_formula')}</span>
      <input className="rounded border px-2 py-1 w-[36rem] font-mono" value={raid.formula ?? ''} onChange={(e) => setRaid({ ...raid, formula: e.target.value })} /></label>
    <div className="text-xs text-slate-500">{t('raid_formula_help')}</div>
    <button onClick={save} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
    <div className="pt-3 font-semibold">{t('raid_test')}</div>
    <div className="flex items-center gap-2">{STATS.map((k) => <label key={k} className="flex items-center gap-1">{t(k)}<input className={inp} type="number" value={rs[k]} onChange={(e) => setRs({ ...rs, [k]: Number(e.target.value) })} /></label>)}</div>
    <label className="flex items-center gap-2">{t('raid_victim_coins')}<input className={inp} type="number" value={rc} onChange={(e) => setRc(Number(e.target.value))} /></label>
    <button onClick={raidTest} className="rounded bg-slate-800 px-3 py-1 text-white">{t('formula_run')}</button>
    {took !== null && <div className="text-sm">{t('raid_took')} <b>{took.toLocaleString()}</b></div>}
  </section>;
}
