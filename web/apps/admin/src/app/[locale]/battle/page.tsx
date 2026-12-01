'use client';
// 對戰 (owner 12-01): the fight rules (setting battle_rules), the rewards and their odds (battle_rewards), a simulator
// (the same simulate() the game uses) and the latest fights. Edits save through PUT /admin/settings/{key}.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type Rules = Record<string, number>;
type Item = { kind: string; amount: number | number[]; weight?: number };
type Rewards = { win: Record<string, number | number[]>; lose: Record<string, number | number[]>; bundles: { pick: number; tiers: string[]; items: Record<string, Item[]> } };
type Sim = { n: number; win_rate: number; rounds: number; left_a: number; left_b: number; sample: number[][] };
type Row = { id: string; me: Record<string, string>; foe: { kind: string; name: Record<string, string> }; era: string; event: string; prefer: string;
             fee: number; won: boolean; rounds: number; started_at: number; skipped: boolean; credited_at: number | null; rewards: Record<string, number>; timeline: number[][] };
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const RULES = ['rounds', 'minutes', 'base_dmg', 'spread', 'hit_base', 'hit_int', 'crit', 'crit_x', 'prefer_bonus', 'skip_gems_per_min'] as const;   // the editable numbers, in this order
const TABS = ['rules', 'rewards', 'simulate', 'list'] as const;
const inp = 'rounded border px-2 py-1 w-24';
const pct = (p: number) => `${(p * 100).toFixed(1)}%`;

export default function BattlePage() {
  const t = useTranslations('battle');                               // 4 languages (i18n/locales/*.json "battle")
  const [tab, setTab] = useState<(typeof TABS)[number]>('rules');
  const [rules, setRules] = useState<Rules | null>(null);
  const [rw, setRw] = useState<Rewards | null>(null);
  const [msg, setMsg] = useState('');
  const [a, setA] = useState<Rules>({ strength: 80, intelligence: 50, endurance: 60, stamina: 100 });   // the simulator's two sides
  const [b, setB] = useState<Rules>({ strength: 60, intelligence: 70, endurance: 50, stamina: 100 });
  const [prefer, setPrefer] = useState('');
  const [sim, setSim] = useState<Sim | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [open, setOpen] = useState<string | null>(null);              // a fight's timeline shown

  useEffect(() => {
    api<{ value: Rules }>('/settings/battle_rules').then((r) => setRules(r.value)).catch((e) => setMsg(e.message));
    api<{ value: Rewards }>('/settings/battle_rewards').then((r) => setRw(r.value)).catch((e) => setMsg(e.message));
    api<Row[]>('/battles?limit=100').then(setRows).catch(() => {});
  }, []);
  const save = (key: string, value: unknown) => api(`/settings/${key}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value }) })
    .then(() => setMsg(t('saved'))).catch((e) => setMsg(e.message));
  const run = () => api<Sim>('/battle/simulate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ a, b, prefer: prefer || null, n: 1000 }) })
    .then(setSim).catch((e) => setMsg(e.message));

  // each tier's items as real odds (the table to publish): P(item) = P(item in its tier) for one bundle of that tier
  const odds = rw ? Object.entries(rw.bundles.items).flatMap(([tier, items]) => {
    const tot = items.reduce((s, i) => s + (i.weight ?? 1), 0);
    return items.map((i) => ({ tier, kind: i.kind, amount: i.amount, p: (i.weight ?? 1) / tot, count: rw.bundles.tiers.filter((x) => x === tier).length }));
  }) : [];

  return <div className="space-y-4">
    <Breadcrumbs items={[{ label: t('title') }]} />
    <div className="flex gap-2">{TABS.map((k) => <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1 ${tab === k ? 'bg-slate-800 text-white' : 'bg-slate-100'}`}>{t(`tab_${k}`)}</button>)}</div>
    {msg && <div className="text-sm text-slate-600">{msg}</div>}

    {tab === 'rules' && rules && <section className="space-y-2">
      {RULES.map((k) => <label key={k} className="flex items-center gap-3">
        <span className="w-48">{t(`rule_${k}`)}</span>
        <input className={inp} type="number" step="any" value={rules[k] ?? ''} onChange={(e) => setRules({ ...rules, [k]: Number(e.target.value) })} />
        <span className="text-xs text-slate-500">{t(`rule_${k}_help`)}</span></label>)}
      <button onClick={() => save('battle_rules', rules)} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
    </section>}

    {tab === 'rewards' && rw && <section className="space-y-3">
      {(['win', 'lose'] as const).map((side) => <div key={side} className="flex items-center gap-3">
        <span className="w-24 font-semibold">{t(side)}</span>
        {(['coin_x', 'gem', 'egg'] as const).map((k) => <label key={k} className="flex items-center gap-1">{t(`rw_${k}`)}
          <input className={inp} value={JSON.stringify(rw[side][k] ?? 0)} onChange={(e) => { try { setRw({ ...rw, [side]: { ...rw[side], [k]: JSON.parse(e.target.value) } }); } catch { /* typing */ } }} /></label>)}
      </div>)}
      <label className="flex items-center gap-2">{t('pick')}<input className={inp} type="number" value={rw.bundles.pick} onChange={(e) => setRw({ ...rw, bundles: { ...rw.bundles, pick: Number(e.target.value) } })} /></label>
      <table className="text-sm"><thead><tr><th>{t('tier')}</th><th>{t('kind')}</th><th>{t('amount')}</th><th>{t('weight')}</th><th>{t('odds')}</th></tr></thead>
        <tbody>{odds.map((o, i) => <tr key={i}><td>{t(`tier_${o.tier}`)} ×{o.count}</td><td>{t(`kind_${o.kind}`)}</td><td>{JSON.stringify(o.amount)}</td>
          <td>{rw.bundles.items[o.tier].find((x) => x.kind === o.kind)?.weight ?? 1}</td><td>{pct(o.p)}</td></tr>)}</tbody></table>
      <button onClick={() => save('battle_rewards', rw)} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
    </section>}

    {tab === 'simulate' && <section className="space-y-3">
      {[['A', a, setA], ['B', b, setB]].map(([n, s, set]) => <div key={n as string} className="flex items-center gap-2">
        <span className="w-6 font-semibold">{n as string}</span>
        {STATS.map((k) => <label key={k} className="flex items-center gap-1">{t(k)}<input className={inp} type="number" value={(s as Rules)[k]}
          onChange={(e) => (set as (x: Rules) => void)({ ...(s as Rules), [k]: Number(e.target.value) })} /></label>)}</div>)}
      <label className="flex items-center gap-2">{t('prefer')}<select className="rounded border px-2 py-1" value={prefer} onChange={(e) => setPrefer(e.target.value)}>
        <option value="">—</option>{STATS.slice(0, 3).map((k) => <option key={k} value={k}>{t(k)}</option>)}</select></label>
      <button onClick={run} className="rounded bg-slate-800 px-3 py-1 text-white">{t('run')}</button>
      {sim && <div className="space-y-2 text-sm">
        <div>{t('win_rate')} A {pct(sim.win_rate)} · {t('mean_rounds')} {sim.rounds.toFixed(1)} · {t('left')} A {sim.left_a.toFixed(1)} / B {sim.left_b.toFixed(1)}</div>
        <Curve line={sim.sample} />                                    {/* one fight's stamina, as the game plays it */}
      </div>}
    </section>}

    {tab === 'list' && <table className="text-sm">
      <thead><tr><th>{t('started')}</th><th>{t('me')}</th><th>{t('foe')}</th><th>{t('event')}</th><th>{t('prefer')}</th><th>{t('fee')}</th><th>{t('result')}</th><th>{t('rewards')}</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === r.id ? null : r.id)}>
        <td>{new Date(r.started_at).toLocaleString()}</td><td>{r.me?.zh_tw}</td><td>{r.foe.name?.zh_tw}</td><td>{r.era} {r.event}</td>
        <td>{r.prefer ? t(r.prefer) : '—'}</td><td>{r.fee.toLocaleString()}</td><td>{r.won ? t('win') : t('lose')} · {r.rounds}{r.skipped ? ` · ${t('skipped')}` : ''}</td>
        <td>{Object.entries(r.rewards).filter(([, v]) => v).map(([k, v]) => `${t(`kind_${k}`)} ${v}`).join(' · ')}</td>
        {open === r.id && <td colSpan={8}><Curve line={r.timeline} /></td>}</tr>)}</tbody></table>}
  </div>;
}

function Curve({ line }: { line: number[][] }) {                     // two stamina lines (A blue, B red) over the rounds
  const W = 480, H = 120, n = Math.max(1, line[line.length - 1][0]), m = Math.max(1, ...line.flatMap((x) => [x[1], x[2]]));
  const path = (k: 1 | 2) => line.map((x, i) => `${i ? 'L' : 'M'}${(x[0] / n) * W},${H - (x[k] / m) * H}`).join(' ');
  return <svg width={W} height={H} className="rounded border bg-white"><path d={path(1)} fill="none" stroke="#2f6fb5" strokeWidth={2} /><path d={path(2)} fill="none" stroke="#c0392b" strokeWidth={2} /></svg>;
}
