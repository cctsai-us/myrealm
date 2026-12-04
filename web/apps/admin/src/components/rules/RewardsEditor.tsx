'use client';                                                        // state + clicks in the browser
// 出擊獎勵 (setting battle_rewards), moved from 對戰's 獎勵 tab to 遊戲 › 規則 › 費用 (owner 12-03); same labels (battle.*).
import { useEffect, useState } from 'react';                         // the setting, load once
import { useTranslations } from 'next-intl';                         // battle.* labels (unchanged)
import { api } from '@/lib/api';                                     // GET / PUT /admin/settings/battle_rewards

type Item = { kind: string; amount: number | number[]; weight?: number };
type Rewards = { win: Record<string, number | number[]>; lose: Record<string, number | number[]>; bundles: { pick: number; tiers: string[]; items: Record<string, Item[]> } };
const inp = 'rounded border px-2 py-1 w-24';                         // as on 對戰
const pct = (p: number) => `${(p * 100).toFixed(1)}%`;               // as on 對戰

export default function RewardsEditor() {
  const t = useTranslations('battle');                               // the same 4-language labels as before the move
  const [rw, setRw] = useState<Rewards | null>(null);                // battle_rewards
  const [msg, setMsg] = useState('');                                // last result / the server's reason
  useEffect(() => { api<{ value: Rewards }>('/settings/battle_rewards').then((r) => setRw(r.value)).catch((e) => setMsg(e.message)); }, []);
  const save = () => api('/settings/battle_rewards', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value: rw }) })
    .then(() => setMsg(t('saved'))).catch((e) => setMsg(e.message));
  // each tier's items as real odds (the table to publish): P(item) = P(item in its tier) for one bundle of that tier
  const odds = rw ? Object.entries(rw.bundles.items).flatMap(([tier, items]) => {
    const tot = items.reduce((s, i) => s + (i.weight ?? 1), 0);
    return items.map((i) => ({ tier, kind: i.kind, amount: i.amount, p: (i.weight ?? 1) / tot, count: rw.bundles.tiers.filter((x) => x === tier).length }));
  }) : [];
  if (!rw) return msg ? <div className="text-sm text-slate-600">{msg}</div> : null;
  return <section className="space-y-3">
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    {(['win', 'lose'] as const).map((side) => <div key={side} className="flex items-center gap-3">
      <span className="w-24 font-semibold">{t(side)}</span>
      {(['coin_x', 'gem', 'egg'] as const).map((k) => <label key={k} className="flex items-center gap-1">{t(`rw_${k}`)}
        <input className={inp} value={JSON.stringify(rw[side][k] ?? 0)} onChange={(e) => { try { setRw({ ...rw, [side]: { ...rw[side], [k]: JSON.parse(e.target.value) } }); } catch { /* typing */ } }} /></label>)}
    </div>)}
    <label className="flex items-center gap-2">{t('pick')}<input className={inp} type="number" value={rw.bundles.pick} onChange={(e) => setRw({ ...rw, bundles: { ...rw.bundles, pick: Number(e.target.value) } })} /></label>
    <table className="text-sm"><thead><tr><th>{t('tier')}</th><th>{t('kind')}</th><th>{t('amount')}</th><th>{t('weight')}</th><th>{t('odds')}</th></tr></thead>
      <tbody>{odds.map((o, i) => <tr key={i}><td>{t(`tier_${o.tier}`)} ×{o.count}</td><td>{t(`kind_${o.kind}`)}</td><td>{JSON.stringify(o.amount)}</td>
        <td>{rw.bundles.items[o.tier].find((x) => x.kind === o.kind)?.weight ?? 1}</td><td>{pct(o.p)}</td></tr>)}</tbody></table>
    <button onClick={save} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button>
  </section>;
}
