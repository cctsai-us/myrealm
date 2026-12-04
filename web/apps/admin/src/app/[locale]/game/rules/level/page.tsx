'use client';                                                        // state + clicks in the browser
// 遊戲 › 規則 › 玩家等級 (owner 12-04): points per action / result (setting player_level_rules.xp), the level formula
// (need, variable N) and the top level (max); a preview of the xp each level needs. Saves through PUT /admin/settings.
import { useEffect, useState } from 'react';                         // form state, load once
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則 › 玩家等級

type Rules = { xp?: Record<string, number>; need?: string; max?: number };   // controller/player_level.py
type Codes = { acts: string[]; wins: string[]; sums: string[]; pay: string[] };   // GET /admin/player-level/codes
type One = { rows: { code: string; n: number; xp: number }[]; xp: number; level: number | null; rules_set: boolean };   // GET /admin/player-level/player/{id}
const inp = 'rounded border px-2 py-1 w-24 text-right';              // one look for every number box

export default function PlayerLevelRules() {
  const t = useTranslations('player_level');                         // this page's labels
  const [codes, setCodes] = useState<Codes | null>(null);
  const [xp, setXp] = useState<Record<string, string>>({});          // what is typed ('' = not set)
  const [need, setNeed] = useState('');
  const [max, setMax] = useState('');
  const [rows, setRows] = useState<{ level: number; xp: number }[]>([]);   // the preview
  const [msg, setMsg] = useState('');                                // save result / the server's reason
  const [pid, setPid] = useState('');                                // 試算一位玩家: her id
  const [one, setOne] = useState<One | null>(null);                  // her counts, xp and level (saved rules)
  const [oneMsg, setOneMsg] = useState('');
  useEffect(() => {
    api<Codes>('/player-level/codes').then(setCodes).catch((e) => setMsg((e as Error).message));
    api<{ value: Rules }>('/settings/player_level_rules').then(({ value: v }) => {   // 404 = not set yet
      setXp(Object.fromEntries(Object.entries(v.xp ?? {}).map(([k, n]) => [k, String(n)]))); setNeed(v.need ?? ''); setMax(v.max != null ? String(v.max) : '');
    }).catch(() => {});
  }, []);
  const rules = (): Rules => ({ xp: Object.fromEntries(Object.entries(xp).filter(([, v]) => v !== '').map(([k, v]) => [k, Number(v)])),
                                ...(need ? { need } : {}), ...(max ? { max: Number(max) } : {}) });   // empty boxes are not saved
  const preview = () => api<typeof rows>('/player-level/preview', { method: 'POST', body: JSON.stringify(rules()) })
    .then((r) => { setRows(r); setMsg(''); }).catch((e) => { setRows([]); setMsg((e as Error).message); });
  const save = () => api('/settings/player_level_rules', { method: 'PUT', body: JSON.stringify({ value: rules() }) })
    .then(() => setMsg(t('saved'))).catch((e) => setMsg((e as Error).message));   // player_level.check refused: its reason
  const look = () => api<One>(`/player-level/player/${pid.trim()}`).then((r) => { setOne(r); setOneMsg(''); })
    .catch((e) => { setOne(null); setOneMsg((e as Error).message); });   // 404: no such player
  const label = (c: string) => (c.startsWith('pay:') ? t('pay', { cur: c.slice(4) }) : t(`c_${c}`));
  const Table = ({ title, list, unit }: { title: string; list: string[]; unit: string }) => <section className="space-y-1">
    <h2 className="font-semibold">{title}</h2>
    <table className="w-fit rounded border bg-white text-sm"><tbody>{list.map((c) => <tr key={c} className="border-t">
      <td className="p-2">{label(c)} <span className="text-xs text-slate-400">{c}</span></td>
      <td className="p-2"><input aria-label={c} className={inp} type="number" step="any" value={xp[c] ?? ''}
        onChange={(e) => setXp({ ...xp, [c]: e.target.value })} /></td><td className="p-2 text-xs text-slate-500">{unit}</td></tr>)}</tbody></table></section>;

  return <div className="space-y-4"><Breadcrumbs />
    <p className="text-xs text-slate-500">{t('help')}</p>
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    {codes && <div className="flex flex-wrap items-start gap-6">
      {Table({ title: t('acts'), list: codes.acts, unit: t('per_time') })}
      {Table({ title: t('wins'), list: codes.wins, unit: t('per_time') })}
      {Table({ title: t('sums'), list: [...codes.sums, ...codes.pay], unit: t('per_unit') })}</div>}
    <section className="space-y-2">
      <h2 className="font-semibold">{t('curve')}</h2>
      <label className="flex items-center gap-3"><span className="w-40">{t('need')}</span>
        <input aria-label="need" className="rounded border px-2 py-1 w-64 font-mono" value={need} placeholder="100 * N * N" onChange={(e) => setNeed(e.target.value)} /></label>
      <p className="text-xs text-slate-500">{t('need_help')}</p>
      <label className="flex items-center gap-3"><span className="w-40">{t('max')}</span>
        <input aria-label="max" className={inp} type="number" min={1} value={max} onChange={(e) => setMax(e.target.value)} /></label>
      <div className="flex gap-2">
        <button onClick={preview} className="rounded bg-slate-100 px-3 py-1">{t('preview')}</button>
        <button onClick={save} className="rounded bg-slate-800 px-3 py-1 text-white">{t('save')}</button></div>
      {rows.length > 0 && <table className="w-fit rounded border bg-white text-sm"><thead><tr><th className="p-2">Lv</th><th className="p-2 text-right">{t('xp_needed')}</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.level} className="border-t"><td className="p-2 text-center">{r.level}</td>
          <td className="p-2 text-right font-mono">{Math.round(r.xp).toLocaleString()}</td></tr>)}</tbody></table>}
    </section>
    <section className="space-y-2">{/* one player's level from the DB, by the SAVED rules */}
      <h2 className="font-semibold">{t('one')}</h2>
      <p className="text-xs text-slate-500">{t('one_help')}</p>
      <div className="flex items-center gap-2">
        <input aria-label="player_id" className="rounded border px-2 py-1 w-96 font-mono" placeholder={t('one_id')} value={pid} onChange={(e) => setPid(e.target.value)} />
        <button onClick={look} disabled={!pid.trim()} className="rounded bg-slate-100 px-3 py-1 disabled:opacity-40">{t('one_go')}</button>
        {oneMsg && <span className="text-sm text-red-600">{oneMsg}</span>}</div>
      {one && <>
        <p data-testid="one-sum" className="text-sm">{one.rules_set ? t('one_sum', { xp: Math.round(one.xp).toLocaleString(), level: one.level ?? '–' }) : t('one_unset')}</p>
        <table className="w-fit rounded border bg-white text-sm"><thead><tr><th className="p-2 text-left">{t('code')}</th><th className="p-2 text-right">{t('count')}</th><th className="p-2 text-right">{t('xp')}</th></tr></thead>
          <tbody>{one.rows.map((r) => <tr key={r.code} data-code={r.code} className="border-t"><td className="p-2">{label(r.code)} <span className="text-xs text-slate-400">{r.code}</span></td>
            <td className="p-2 text-right font-mono">{r.n.toLocaleString()}</td><td className="p-2 text-right font-mono">{r.xp ? r.xp.toLocaleString() : '–'}</td></tr>)}</tbody></table></>}
    </section>
  </div>;
}
