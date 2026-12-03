'use client';
// 對戰 (owner 12-01): the fight rules (setting battle_rules), the rewards and their odds (battle_rewards), a simulator
// (the same simulate() the game uses) and the latest fights. Edits save through PUT /admin/settings/{key}.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type Rules = Record<string, number>;
type TS = Record<string, unknown>;                                 // setting tester_settings: {setting key: the testers' value} (owner 12-03)
type Fixed = { n: number; reels: string[] };                       // 指定結果: her n-th spin -> 3 symbols (moved from the 拉霸機 page)
type Item = { kind: string; amount: number | number[]; weight?: number };
type Rewards = { win: Record<string, number | number[]>; lose: Record<string, number | number[]>; bundles: { pick: number; tiers: string[]; items: Record<string, Item[]> } };
type After = { won: boolean; rounds: number; a_after: Rules; b_after: Rules };   // the stat formula tester (owner 12-02)
type Sim = { n: number; win_rate: number; rounds: number; left_a: number; left_b: number; sample: number[][] };
type Row = { id: string; me: Record<string, string>; foe: { kind: string; name: Record<string, string> }; era: string; event: string; prefer: string;
             fee: number; won: boolean; rounds: number; started_at: number; skipped: boolean; credited_at: number | null; rewards: Record<string, number>; timeline: number[][] };
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const RULES = ['rounds', 'minutes', 'base_dmg', 'spread', 'hit_base', 'hit_int', 'crit', 'crit_x', 'prefer_bonus', 'skip_gems_per_min', 'claim_minutes'] as const;   // claim_minutes: 領取 deadline (owner 12-02)   // the editable numbers, in this order
const TABS = ['rules', 'rewards', 'raid', 'friends', 'simulate', 'list', 'test'] as const;   // test: tester_settings (owner 12-03)
const RAID = ['minutes', 'cooldown_hours', 'min_coins', 'defense'] as const;   // setting raid_rules (owner 12-02: + formula, victim_weights.friend)
const FRIEND = ['max', 'pending_max'] as const;                    // setting friend_rules (owner 12-02); empty = no limit
const inp = 'rounded border px-2 py-1 w-24';
const pct = (p: number) => `${(p * 100).toFixed(1)}%`;

export default function BattlePage() {
  const t = useTranslations('battle');                               // 4 languages (i18n/locales/*.json "battle")
  const [tab, setTab] = useState<(typeof TABS)[number]>('rules');
  const [rules, setRules] = useState<Rules | null>(null);
  const [rw, setRw] = useState<Rewards | null>(null);
  const [raid, setRaid] = useState<{ [k: string]: number | string | Record<string, number> | undefined; formula?: string; victim_weights?: Record<string, number> } | null>(null);   // 搜寶 rules (numbers + formula + weights)
  const [rs, setRs] = useState<Rules>({ strength: 60, intelligence: 50, endurance: 40, stamina: 80 });   // the 搜寶 tester's maid
  const [rc, setRc] = useState(100000);                               // the tester's victim wallet
  const [took, setTook] = useState<number | null>(null);
  const [fr, setFr] = useState<Record<string, number | boolean | undefined>>({});   // 好友 rules (friend_rules)
  const [msg, setMsg] = useState('');
  const [a, setA] = useState<Rules>({ strength: 80, intelligence: 50, endurance: 60, stamina: 100 });   // the simulator's two sides
  const [b, setB] = useState<Rules>({ strength: 60, intelligence: 70, endurance: 50, stamina: 100 });
  const [prefer, setPrefer] = useState('');
  const [sim, setSim] = useState<Sim | null>(null);
  const [sf, setSf] = useState<Record<string, string>>({});          // battle_rules.stat_formula: one formula per stat (owner 12-02)
  const [aMax, setAMax] = useState<Rules>({ strength: 100, intelligence: 100, endurance: 100, stamina: 100 });   // the tester's caps (B blank = a rift)
  const [bMax, setBMax] = useState<Partial<Rules>>({});
  const [aft, setAft] = useState<After | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [open, setOpen] = useState<string | null>(null);              // a fight's timeline shown
  const [ts, setTs] = useState<TS>({});                              // tester_settings (owner 12-03)
  const [syms, setSyms] = useState<{ id: string; name: Record<string, string> }[]>([]);   // slot symbols for 指定結果
  const loadTs = () => api<{ value: TS }>('/settings/tester_settings').then((r) => setTs(r.value ?? {})).catch(() => setTs({}));   // 404 = none yet

  useEffect(() => {
    api<{ value: Rules & { stat_formula?: Record<string, string> } }>('/settings/battle_rules').then((r) => { setRules(r.value); setSf(r.value.stat_formula ?? {}); }).catch((e) => setMsg(e.message));
    api<{ value: Rewards }>('/settings/battle_rewards').then((r) => setRw(r.value)).catch((e) => setMsg(e.message));
    api<Row[]>('/battles?limit=100').then(setRows).catch(() => {});
    api<{ value: Record<string, number> }>('/settings/raid_rules').then((r) => setRaid(r.value)).catch(() => {});
    api<{ value: Record<string, number | boolean> }>('/settings/friend_rules').then((r) => setFr(r.value)).catch(() => {});   // missing: empty form
    loadTs(); api<{ data: { symbols: { id: string; name: Record<string, string> }[] } }>('/slot').then((r) => setSyms(r.data.symbols)).catch(() => {});   // 測試 tab
  }, []);
  const sub = (k: string, f: string, v: string) => {                 // one number inside a dict setting; blank = the normal value
    const o = { ...((ts[k] as Record<string, number>) ?? {}) }; if (v === '') delete o[f]; else o[f] = Number(v);
    const n = { ...ts }; if (Object.keys(o).length) n[k] = o; else delete n[k]; setTs(n); };
  const fixed = (ts.slot_fixed_spins as Fixed[] | undefined) ?? [];   // the testers' 指定結果 rows
  const setFixed = (f: Fixed[]) => { const n = { ...ts }; if (f.length) n.slot_fixed_spins = f; else delete n.slot_fixed_spins; setTs(n); };   // none = no 指定結果
  const fx = (i: number, p: Partial<Fixed>) => setFixed(fixed.map((x, j) => (j === i ? { ...x, ...p } : x)));   // edit one row
  const saveTs = () => api('/settings/tester_settings', { method: 'PUT', body: JSON.stringify({ value: { ...ts, ...(fixed.length ? { slot_fixed_spins: [...fixed].sort((x, y) => x.n - y.n) } : {}) } }) })
    .then(loadTs).then(() => setMsg(t('test_saved'))).catch((e) => setMsg(e.message));   // a bad value: the server's 400 message
  const num = (k: string, f: string) => String(((ts[k] as Record<string, number> | undefined) ?? {})[f] ?? '');   // the input's text; blank = not set
  const save = (key: string, value: unknown) => api(`/settings/${key}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value }) })
    .then(() => setMsg(t('saved'))).catch((e) => setMsg(e.message));
  const side = (v: Rules, m: Partial<Rules>) => Object.fromEntries(STATS.map((k) => [k, { value: v[k], max: m[k] ?? null }]));   // {stat: {value, max}}
  const test = () => api<After>('/battle/stat-test', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ a: side(a, aMax), b: side(b, bMax), prefer: prefer || null, seed: 1, formulas: sf }) }).then(setAft).catch((e) => setMsg(e.message));   // not saved
  const raidTest = () => api<{ take: number }>('/raid/test', { method: 'POST', headers: { 'Content-Type': 'application/json' },   // owner 12-02: the formula typed here (not saved)
    body: JSON.stringify({ stats: Object.fromEntries(STATS.map((k) => [k, { value: rs[k], max: aMax[k] }])), coins: rc, rules: raid }) }).then((r) => setTook(r.take)).catch((e) => setMsg(e.message));   // caps: the 模擬 tab's A max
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
      <div className="pt-2 font-semibold">{t('stat_formula')}</div>
      <div className="text-xs text-slate-500">{t('stat_formula_help')}</div>
      {STATS.map((k) => <label key={k} className="flex items-center gap-3">
        <span className="w-48">{t(k)}</span>
        <input className="rounded border px-2 py-1 w-[36rem] font-mono" value={sf[k] ?? ''} onChange={(e) => setSf({ ...sf, [k]: e.target.value })} /></label>)}
      <button onClick={() => save('battle_rules', { ...rules, stat_formula: Object.fromEntries(Object.entries(sf).filter(([, v]) => v.trim())) })} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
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

    {tab === 'raid' && raid && <section className="space-y-2">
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
      <button onClick={() => save('raid_rules', Object.fromEntries(Object.entries(raid).filter(([k]) => ['formula', 'victim_weights', ...RAID].includes(k))))} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>   {/* owner 12-02: the old keys (shares, sizes, minutes ranges) are dropped */}
      <div className="pt-3 font-semibold">{t('raid_test')}</div>
      <div className="flex items-center gap-2">{STATS.map((k) => <label key={k} className="flex items-center gap-1">{t(k)}<input className={inp} type="number" value={rs[k]} onChange={(e) => setRs({ ...rs, [k]: Number(e.target.value) })} /></label>)}</div>
      <label className="flex items-center gap-2">{t('raid_victim_coins')}<input className={inp} type="number" value={rc} onChange={(e) => setRc(Number(e.target.value))} /></label>
      <button onClick={raidTest} className="rounded bg-slate-800 px-3 py-1 text-white">{t('formula_run')}</button>
      {took !== null && <div className="text-sm">{t('raid_took')} <b>{took.toLocaleString()}</b></div>}
    </section>}

    {tab === 'friends' && <section className="space-y-2">
      {FRIEND.map((k) => <label key={k} className="flex items-center gap-3">
        <span className="w-48">{t(`friend_${k}`)}</span>
        <input className={inp} type="number" min={0} value={(fr[k] as number | undefined) ?? ''} onChange={(e) => setFr({ ...fr, [k]: e.target.value === '' ? undefined : Number(e.target.value) })} />   {/* empty = no limit */}
        <span className="text-xs text-slate-500">{t(`friend_${k}_help`)}</span></label>)}
      <label className="flex items-center gap-3">
        <span className="w-48">{t('friend_npc')}</span>
        <input type="checkbox" checked={!!fr.npc} onChange={(e) => setFr({ ...fr, npc: e.target.checked })} />   {/* owner 12-02: NPCs say yes at once */}
        <span className="text-xs text-slate-500">{t('friend_npc_help')}</span></label>
      <button onClick={() => save('friend_rules', Object.fromEntries(Object.entries(fr).filter(([, v]) => v !== undefined)))} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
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
      <div className="pt-3 font-semibold">{t('formula_test')}</div>   {/* owner 12-02: the formulas on the 規則 tab (saved or not) */}
      {[['A', aMax, setAMax], ['B', bMax, setBMax]].map(([n, m, set]) => <div key={n as string} className="flex items-center gap-2">
        <span className="w-16 font-semibold">{n as string} {t('max')}</span>
        {STATS.map((k) => <label key={k} className="flex items-center gap-1">{t(k)}<input className={inp} type="number" value={(m as Partial<Rules>)[k] ?? ''}
          onChange={(e) => (set as (x: Partial<Rules>) => void)({ ...(m as Partial<Rules>), [k]: e.target.value === '' ? undefined : Number(e.target.value) })} /></label>)}</div>)}
      <button onClick={test} className="rounded bg-slate-800 px-3 py-1 text-white">{t('formula_run')}</button>
      {aft && <table className="text-sm"><thead><tr><th></th>{STATS.map((k) => <th key={k} className="px-2">{t(k)}</th>)}</tr></thead>
        <tbody>{([['A', a, aft.a_after], ['B', b, aft.b_after]] as const).map(([n, before, after]) => <tr key={n}><td className="pr-2 font-semibold">{n} {n === 'A' ? (aft.won ? t('win') : t('lose')) : (aft.won ? t('lose') : t('win'))}</td>
          {STATS.map((k) => <td key={k} className="px-2">{before[k]} → <b>{after[k]}</b></td>)}</tr>)}</tbody></table>}
    </section>}

    {tab === 'list' && <table className="text-sm">
      <thead><tr><th>{t('started')}</th><th>{t('me')}</th><th>{t('foe')}</th><th>{t('event')}</th><th>{t('prefer')}</th><th>{t('fee')}</th><th>{t('result')}</th><th>{t('rewards')}</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === r.id ? null : r.id)}>
        <td>{new Date(r.started_at).toLocaleString()}</td><td>{r.me?.zh_tw}</td><td>{r.foe.name?.zh_tw}</td><td>{r.era} {r.event}</td>
        <td>{r.prefer ? t(r.prefer) : '—'}</td><td>{r.fee.toLocaleString()}</td><td>{r.won ? t('win') : t('lose')} · {r.rounds}{r.skipped ? ` · ${t('skipped')}` : ''}</td>
        <td>{Object.entries(r.rewards).filter(([, v]) => v).map(([k, v]) => `${t(`kind_${k}`)} ${v}`).join(' · ')}</td>
        {open === r.id && <td colSpan={8}><Curve line={r.timeline} /></td>}</tr>)}</tbody></table>}

    {tab === 'test' && <section className="space-y-3">{/* owner 12-03: testers differ from players only by these values */}
      <div className="rounded border bg-white p-3 text-sm">{t('test_note')}</div>
      {([['battle_rules', 'minutes', 'test_battle_minutes'], ['raid_rules', 'minutes', 'test_raid_minutes']] as const).map(([k, f, label]) =>
        <label key={k} className="flex items-center gap-3"><span className="w-48">{t(label)}</span>
          <input className={inp} type="number" step="any" value={num(k, f)} onChange={(e) => sub(k, f, e.target.value)} />
          <span className="text-xs text-slate-500">{t(`${label}_help`)}</span></label>)}
      <div className="pt-2 font-semibold">{t('fixed')}</div>
      <div className="text-xs text-slate-500">{t('fixedNote')}</div>
      <table className="bg-white text-sm"><thead className="text-left text-slate-500"><tr>
        <th className="p-2">{t('fixedN')}</th><th className="p-2" colSpan={3}>{t('fixedReels')}</th><th /></tr></thead>
        <tbody>{fixed.map((x, i) => <tr key={i} className="border-t">
          <td className="p-2"><input type="number" min={1} className={`${inp} w-20`} value={x.n} onChange={(e) => fx(i, { n: Number(e.target.value) })} /></td>
          {[0, 1, 2].map((r) => <td key={r} className="p-2">{/* reel r+1 */}
            <select className={inp} value={x.reels[r]} onChange={(e) => fx(i, { reels: x.reels.map((v, j) => (j === r ? e.target.value : v)) })}>
              {syms.map((s) => <option key={s.id} value={s.id}>{s.name.zh_tw ?? s.id}</option>)}</select></td>)}
          <td className="p-2"><button className="text-red-600" onClick={() => setFixed(fixed.filter((_, j) => j !== i))}>✕</button></td></tr>)}</tbody></table>
      <div className="flex gap-2">
        <button className="rounded border bg-white px-3 py-1" disabled={!syms.length} onClick={() => setFixed([...fixed, { n: Math.max(0, ...fixed.map((x) => x.n)) + 1, reels: [0, 1, 2].map(() => syms[0].id) }])}>{t('fixedAdd')}</button>
        <button className="rounded bg-slate-800 px-4 py-1 text-white" onClick={saveTs}>{t('test_save')}</button></div>
    </section>}
  </div>;
}

function Curve({ line }: { line: number[][] }) {                     // two stamina lines (A blue, B red) over the rounds
  const W = 480, H = 120, n = Math.max(1, line[line.length - 1][0]), m = Math.max(1, ...line.flatMap((x) => [x[1], x[2]]));
  const path = (k: 1 | 2) => line.map((x, i) => `${i ? 'L' : 'M'}${(x[0] / n) * W},${H - (x[k] / m) * H}`).join(' ');
  return <svg width={W} height={H} className="rounded border bg-white"><path d={path(1)} fill="none" stroke="#2f6fb5" strokeWidth={2} /><path d={path(2)} fill="none" stroke="#c0392b" strokeWidth={2} /></svg>;
}
