'use client';                                                        // state + clicks in the browser
// 出擊獎勵 (setting battle_rewards), moved from 對戰's 獎勵 tab to 遊戲 › 規則 › 費用 (owner 12-03); same labels (battle.*).
import { useEffect, useState } from 'react';                         // the setting, load once
import { useTranslations } from 'next-intl';                         // battle.* labels (unchanged)
import { getRule, putRule } from './eraRule';                         // owner 12-05: this era's era.json rules

type Item = { kind: string; amount: number | number[]; weight?: number };
type Rewards = { win: Record<string, number | number[]>; lose: Record<string, number | number[]>; bundles: { pick: number; tiers: string[]; items: Record<string, Item[]> } };
const inp = 'rounded border px-2 py-1 w-24';                         // as on 對戰
const pct = (p: number) => `${(p * 100).toFixed(1)}%`;               // as on 對戰
const TIERS = ['big', 'mid', 'small'];                               // the bag tiers (labels battle.tier_*)
const KINDS = ['gem', 'coin_x', 'egg'];                               // what a bag holds (labels battle.kind_*)

export default function RewardsEditor({ era }: { era: string }) {   // owner 12-05: this era's battle_rewards
  const t = useTranslations('battle');                               // the same 4-language labels as before the move
  const [rw, setRw] = useState<Rewards | null>(null);                // battle_rewards
  const [msg, setMsg] = useState('');                                // last result / the server's reason
  const [txt, setTxt] = useState<Record<string, string>>({});       // owner 12-05: what is typed ("", "2.", "[0,"): the box never snaps back mid-typing
  const [shared, setShared] = useState(false);                       // not set for this era: the shared value shown
  useEffect(() => { setTxt({}); getRule<Rewards>(era, 'battle_rewards').then((r) => { setRw(r.value); setShared(r.shared); }).catch((e) => setMsg(e.message)); }, [era]);
  const save = () => putRule(era, 'battle_rewards', rw)
    .then(() => { setMsg(t('saved')); setShared(false); }).catch((e) => setMsg(e.message));
  if (!rw) return msg ? <div className="text-sm text-slate-600">{msg}</div> : null;
  // owner 12-05: the bags table, every cell editable (tier, kind, amount, weight), rows added / deleted, bags per tier
  const tiers = Array.from(new Set([...TIERS, ...Object.keys(rw.bundles.items), ...rw.bundles.tiers]));   // big / mid / small (+ any stored)
  const rows = tiers.flatMap((tier) => (rw.bundles.items[tier] ?? []).map((it, i) => ({ tier, i, it })));
  const p = (tier: string, it: Item) => (it.weight ?? 1) / Math.max(1e-9, (rw.bundles.items[tier] ?? []).reduce((a, x) => a + (x.weight ?? 1), 0));   // its chance in its tier
  const put = (items: Record<string, Item[]>, tiersList = rw.bundles.tiers) => { setRw({ ...rw, bundles: { ...rw.bundles, items, tiers: tiersList } }); setTxt({}); };
  const setItem = (tier: string, i: number, patch: Partial<Item>) => setRw({ ...rw, bundles: { ...rw.bundles, items: { ...rw.bundles.items,
    [tier]: (rw.bundles.items[tier] ?? []).map((x, j) => (j === i ? { ...x, ...patch } : x)) } } });
  const del = (tier: string, i: number) => put({ ...rw.bundles.items, [tier]: (rw.bundles.items[tier] ?? []).filter((_, j) => j !== i) });
  const move = (tier: string, i: number, to: string) => { const it = rw.bundles.items[tier][i];
    put({ ...rw.bundles.items, [tier]: rw.bundles.items[tier].filter((_, j) => j !== i), [to]: [...(rw.bundles.items[to] ?? []), it] }); };
  const add = () => put({ ...rw.bundles.items, [tiers[tiers.length - 1]]: [...(rw.bundles.items[tiers[tiers.length - 1]] ?? []), { kind: 'coin_x', amount: 0, weight: 1 }] });
  const setCount = (tier: string, n: number) => put(rw.bundles.items, tiers.flatMap((x) => Array(x === tier ? n : rw.bundles.tiers.filter((y) => y === x).length).fill(x)));
  return <section className="space-y-3">
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    {shared && <div className="text-sm text-amber-700">{t('shared')}</div>}
    {(['win', 'lose'] as const).map((side) => <div key={side} className="flex items-center gap-3">
      <span className="w-24 font-semibold">{t(side)}</span>
      {(['coin_x', 'gem', 'egg'] as const).map((k) => <label key={k} className="flex items-center gap-1">{t(`rw_${k}`)}
        <input className={inp} value={txt[`${side}.${k}`] ?? JSON.stringify(rw[side][k] ?? 0)} onChange={(e) => { const v = e.target.value; setTxt({ ...txt, [`${side}.${k}`]: v });   // keep the text as typed
          try { setRw({ ...rw, [side]: { ...rw[side], [k]: JSON.parse(v) } }); } catch { /* not a number yet: kept as text, the value waits */ } }} /></label>)}
    </div>)}
    <label className="flex items-center gap-2">{t('pick')}<input className={inp} type="number" value={rw.bundles.pick} onChange={(e) => setRw({ ...rw, bundles: { ...rw.bundles, pick: Number(e.target.value) } })} /></label>
    <div className="flex items-center gap-3 text-sm">{t('bw_count')}{tiers.map((tr) => <label key={tr} className="flex items-center gap-1">{t(`tier_${tr}`)}   {/* owner 12-05: how many bags of each tier */}
      <input className="w-16 rounded border px-2 py-1" type="number" min={0} value={rw.bundles.tiers.filter((x) => x === tr).length}
        onChange={(e) => setCount(tr, Math.max(0, Number(e.target.value) || 0))} /></label>)}</div>
    <table className="text-sm"><thead><tr><th className="pr-2 text-left">{t('tier')}</th><th className="pr-2 text-left">{t('kind')}</th><th className="pr-2 text-left">{t('amount')}</th>
      <th className="pr-2 text-left">{t('weight')}</th><th className="pr-2 text-left">{t('odds')}</th><th /></tr></thead>
      <tbody>{rows.map(({ tier, i, it }) => <tr key={`${tier}.${i}`}>{/* owner 12-05: every cell editable */}
        <td className="pr-2"><select className="rounded border px-1 py-1" value={tier} onChange={(e) => move(tier, i, e.target.value)}>
          {tiers.map((x) => <option key={x} value={x}>{t(`tier_${x}`)}</option>)}</select></td>
        <td className="pr-2"><select className="rounded border px-1 py-1" value={it.kind} onChange={(e) => setItem(tier, i, { kind: e.target.value })}>
          {KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}</select></td>
        <td className="pr-2"><input className={inp} value={txt[`${tier}.${i}.amount`] ?? JSON.stringify(it.amount)} onChange={(e) => { const v = e.target.value; setTxt({ ...txt, [`${tier}.${i}.amount`]: v });
          try { setItem(tier, i, { amount: JSON.parse(v) }); } catch { /* typing */ } }} /></td>{/* a number or [min,max] */}
        <td className="pr-2"><input className="w-16 rounded border px-2 py-1" type="number" min={0} step="any" value={txt[`${tier}.${i}.weight`] ?? (it.weight ?? 1)}
          onChange={(e) => { const v = e.target.value; setTxt({ ...txt, [`${tier}.${i}.weight`]: v }); if (v !== '') setItem(tier, i, { weight: Number(v) }); }} /></td>
        <td className="pr-2">{pct(p(tier, it))}</td>
        <td><button className="text-red-700" onClick={() => del(tier, i)}>{t('bw_del')}</button></td></tr>)}
        <tr><td colSpan={6}><button className="text-slate-700 underline" onClick={add}>{t('bw_add')}</button></td></tr></tbody></table>
    <button onClick={save} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
  </section>;
}
