'use client';                                                        // state + clicks in the browser
// Attack (owner 12-05), top of 遊戲 › 規則 › 費用: setting attack_rules. Fee = X x Y, Y = max(my maid's level in the
// random event's stat, the foe maid's); a win pays fee x a multiplier drawn by its odds. Saved whole (PUT), checked by
// the server (fees.check_attack: odds must sum to 1). X empty = Attack keeps the old fee rules.
import { useEffect, useState } from 'react';                         // the setting, load once
import { useTranslations } from 'next-intl';                         // fees.* labels
import { getRule, putRule } from './eraRule';                         // owner 12-05: this era's era.json rules

type Rules = { x: number | null; payout: number[]; prob: number[]; stamina_left?: { diff_min: number[]; x: number[] } };   // owner 12-05: + stamina left by points diff
const inp = 'rounded border px-2 py-1 w-24';                         // as the other rule editors

export default function AttackEditor({ era }: { era: string }) {   // owner 12-05: this era's attack_rules
  const t = useTranslations('fees');
  const [r, setR] = useState<Rules | null>(null);                    // attack_rules (empty when not set yet)
  const [msg, setMsg] = useState('');                                // last result / the server's reason
  const [txt, setTxt] = useState<Record<string, string>>({});       // typed text ("-", ""): the box never snaps back
  const [shared, setShared] = useState(false);                       // not set for this era: the shared value shown
  useEffect(() => { getRule<Rules>(era, 'attack_rules').then((x) => { setR(x.value ?? { x: null, payout: [], prob: [] }); setShared(x.shared); }).catch((e) => setMsg((e as Error).message)); }, [era]);
  if (!r) return null;
  const sl = r.stamina_left ?? { diff_min: [], x: [] };              // not set yet: no rows (the owner fills them in)
  const setSl = (v: { diff_min: number[]; x: number[] }) => setR({ ...r, stamina_left: v });
  const sum = r.prob.reduce((a, b) => a + (Number(b) || 0), 0);      // must be 1 (the server checks too)
  const cell = (k: 'payout' | 'prob', i: number) => <input className={inp} type="number" step="any" value={r[k][i]}
    onChange={(e) => setR({ ...r, [k]: r[k].map((v, j) => (j === i ? Number(e.target.value) : v)) })} />;
  const save = () => putRule(era, 'attack_rules', r)
    .then(() => { setMsg(t('saved')); setShared(false); }).catch((e) => setMsg((e as Error).message));   // check_attack refused it: its reason
  return <div className="space-y-2">
    <p className="text-sm text-slate-600">{t('attack_how')}</p>
    {shared && <p className="text-sm text-amber-700">{t('shared')}</p>}
    <label className="flex items-center gap-2">{t('attack_x')}
      <input className={inp} type="number" step="any" value={r.x ?? ''} onChange={(e) => setR({ ...r, x: e.target.value === '' ? null : Number(e.target.value) })} /></label>
    <table className="text-sm"><thead><tr><th className="pr-3 text-left">{t('attack_payout')}</th><th className="pr-3 text-left">{t('attack_prob')}</th><th /></tr></thead>
      <tbody>{r.payout.map((_, i) => <tr key={i}><td className="pr-3">{cell('payout', i)}</td><td className="pr-3">{cell('prob', i)}</td>
        <td><button className="text-red-700" onClick={() => setR({ ...r, payout: r.payout.filter((_, j) => j !== i), prob: r.prob.filter((_, j) => j !== i) })}>{t('attack_del')}</button></td></tr>)}
        <tr><td colSpan={3}><button className="text-slate-700 underline" onClick={() => setR({ ...r, payout: [...r.payout, 0], prob: [...r.prob, 0] })}>{t('attack_add')}</button></td></tr>
      </tbody></table>
    <div className={`text-sm ${Math.abs(sum - 1) < 1e-6 ? 'text-slate-600' : 'text-red-700'}`}>{t('attack_sum', { n: Number(sum.toFixed(6)) })}</div>
    <h4 className="pt-2 font-semibold">{t('sl_title')}</h4>{/* owner 12-05: the Attack's win / loss and my stamina left */}
    <p className="text-sm text-slate-600">{t('sl_how')}</p>
    <table className="text-sm"><thead><tr><th className="pr-3 text-left">{t('sl_diff')}</th><th className="pr-3 text-left">{t('sl_x')}</th><th /></tr></thead>
      <tbody>{sl.diff_min.map((_, i) => <tr key={i}>{(['diff_min', 'x'] as const).map((k) => <td key={k} className="pr-3">
        <input className={inp} type="number" step="any" value={txt[`${k}.${i}`] ?? sl[k][i]} onChange={(e) => { const v = e.target.value;
          setTxt({ ...txt, [`${k}.${i}`]: v }); if (v !== '' && v !== '-') setSl({ ...sl, [k]: sl[k].map((y, j) => (j === i ? Number(v) : y)) }); }} /></td>)}
        <td><button className="text-red-700" onClick={() => { setTxt({}); setSl({ diff_min: sl.diff_min.filter((_, j) => j !== i), x: sl.x.filter((_, j) => j !== i) }); }}>{t('attack_del')}</button></td></tr>)}
        <tr><td colSpan={3}><button className="text-slate-700 underline" onClick={() => setSl({ diff_min: [...sl.diff_min, 0], x: [...sl.x, 0] })}>{t('attack_add')}</button></td></tr>
      </tbody></table>
    <button onClick={save} className="rounded bg-slate-800 px-3 py-1 text-white">{t('attack_save')}</button>
    {msg && <span className="ml-2 text-sm text-slate-600">{msg}</span>}
  </div>;
}
