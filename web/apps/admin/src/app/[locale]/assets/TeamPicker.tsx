'use client';                                                        // admin page runs in the browser
// 合照 (owner 12-04): any characters, mixed — non-era maids, era figures, fig-maids, regular maids, era (starter) maids,
// rifts. Filters only browse (非時代 / 時代 + era + type); ticks stay when the filter changes. The list shows only
// characters with a full approved angle set (front + left 45 + right 45): GET /team/characters.
import { useEffect, useState } from 'react';                         // state
import { useLocale, useTranslations } from 'next-intl';             // ui text, the page language
import { api } from '@/lib/api';                                     // same-origin admin API

type Name4 = Record<string, string>;                                 // {en, ja, zh_tw, zh_cn}
type Char = { id: string; name: Name4; sets: Record<string, Record<string, string>> };   // set -> yaw -> asset id
type Pick = Char & { set: string };                                  // a ticked character + the set it uses
type Layout = { code: string; name: Name4; slots: number };          // GET /team-layouts
const TYPES = ['fig', 'fig_maid', 'reg_maid', 'era_maid', 'rift'] as const;   // 人物 / 人物女僕 / 一般女僕 / 時代女僕 / rift
const YAWS = ['-45', '0', '45'];                                     // left 45, front, right 45

export default function TeamPicker({ layouts, busy, onQueued }: {
  layouts: Layout[]; busy: boolean; onQueued: (ids: string[]) => void }) {   // layouts; a team job running; queued job ids
  const t = useTranslations('assets');
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (Name4 keys)
  const [scope, setScope] = useState<'global' | 'era'>('global');   // 非時代 / 時代
  const [eras, setEras] = useState<{ code: string; name: Name4 | string; counts: unknown }[]>([]);
  const [era, setEra] = useState('');                                // era code
  const [typ, setTyp] = useState<(typeof TYPES)[number]>('fig');     // character type
  const [list, setList] = useState<Char[]>([]);                      // characters with a full angle set
  const [picks, setPicks] = useState<Pick[]>([]);                    // ticked, in order = slot order
  const [layout, setLayout] = useState('');                          // layout code
  const [err, setErr] = useState('');
  useEffect(() => { api<typeof eras>('/eras').then((xs) => { const ok = xs.filter((e) => e.counts); setEras(ok); setEra((c) => c || ok[0]?.code || ''); }).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { setLayout((l) => l || layouts[0]?.code || ''); }, [layouts]);
  useEffect(() => {                                                  // the list of this filter
    if (scope === 'era' && !era) return;
    const q = scope === 'global' ? 'scope=global' : `scope=era&era=${encodeURIComponent(era)}&type=${typ}`;
    setErr(''); api<Char[]>(`/team/characters?${q}`).then(setList).catch((e) => { setList([]); setErr(e.message); });
  }, [scope, era, typ]);
  const name = (n: Name4 | string, id: string) => (typeof n === 'string' ? n : n?.[lang] || n?.zh_tw || n?.zh || n?.en) || id;   // era names use zh
  const toggle = (c: Char) => setPicks((ps) => ps.some((p) => p.id === c.id) ? ps.filter((p) => p.id !== c.id)
    : [...ps, { ...c, set: Object.keys(c.sets)[0] }]);               // first set by default
  const setOf = (id: string, set: string) => setPicks((ps) => ps.map((p) => (p.id === id ? { ...p, set } : p)));
  const need = layouts.find((l) => l.code === layout)?.slots ?? 0;   // characters the layout needs
  const go = async () => {                                           // 產合照: picks in order = slot order
    setErr('');
    try {
      const r = await api<{ queued: string | string[] }>('/maids/team', { method: 'POST',
        body: JSON.stringify({ ids: picks.map((p) => p.id), sets: picks.map((p) => p.set), layout }) });
      onQueued(([] as string[]).concat(r.queued));
    } catch (e) { setErr((e as Error).message); }
  };
  const thumb = (id: string) => <img src={`/api/v1/admin/assets/${id}/thumb?size=96`} alt="" loading="lazy" className="h-16 w-11 rounded object-cover object-top" />;
  return (
    <div className="mb-3 rounded border bg-white p-3 text-sm">
      <div className="mb-2 flex flex-wrap items-center gap-3">         {/* filters */}
        <span>{t('teamTitle')}</span>
        {(['global', 'era'] as const).map((s) => (
          <label key={s} className="flex items-center gap-1"><input type="radio" checked={scope === s} onChange={() => setScope(s)} />{t(`teamScope.${s}`)}</label>))}
        {scope === 'era' && (<>
          <select value={era} onChange={(e) => setEra(e.target.value)} className="rounded border px-2 py-1">
            {eras.map((e) => <option key={e.code} value={e.code}>{name(e.name, e.code)}</option>)}</select>
          <select value={typ} onChange={(e) => setTyp(e.target.value as (typeof TYPES)[number])} className="rounded border px-2 py-1">
            {TYPES.map((x) => <option key={x} value={x}>{t(`teamType.${x}`)}</option>)}</select>
        </>)}
        <span className="text-slate-500">{t('teamListCount', { n: list.length })}</span>
      </div>
      <div className="mb-2 flex flex-wrap items-center gap-2 border-y py-2">   {/* the team: order = slot order */}
        <span className="text-slate-500">{t('teamPicked')}</span>
        {picks.map((p, k) => (
          <span key={p.id} className="flex items-center gap-1 rounded-full border border-sky-700 px-2">
            <b>{k + 1}.</b>{name(p.name, p.id)}<span className="text-xs text-slate-500">{p.set}</span>
            <button onClick={() => toggle(p)} aria-label="remove" className="px-1 text-slate-500 hover:text-red-700">✕</button></span>))}
        {!picks.length && <span>—</span>}
        <select value={layout} onChange={(e) => setLayout(e.target.value)} className="ml-auto rounded border px-2 py-1">
          {layouts.map((l) => <option key={l.code} value={l.code}>{name(l.name, l.code)}</option>)}</select>
        <button onClick={go} disabled={picks.length !== need || busy} className="rounded bg-sky-700 px-4 py-1 text-white disabled:opacity-40">{t('teamGo')}</button>
        <span className="text-slate-500">{t('teamHint', { n: need })}</span>
      </div>
      {err && <div className="mb-2 rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <div className="max-h-[32rem] overflow-auto">                    {/* characters with front + both 45 */}
        {list.map((c) => { const k = picks.findIndex((p) => p.id === c.id); const set = k >= 0 ? picks[k].set : Object.keys(c.sets)[0]; return (
          <div key={c.id} className="flex items-center gap-2 border-b py-1">
            <input type="checkbox" checked={k >= 0} onChange={() => toggle(c)} />
            {k >= 0 && <span className="rounded bg-sky-600 px-1 text-white">{k + 1}</span>}
            <span className="w-28">{name(c.name, c.id)}</span><span className="w-28 font-mono text-xs text-slate-400">{c.id}</span>
            {Object.keys(c.sets).length > 1
              ? <select value={set} disabled={k < 0} onChange={(e) => setOf(c.id, e.target.value)} className="rounded border px-1 text-xs">
                  {Object.keys(c.sets).map((s) => <option key={s} value={s}>{s}</option>)}</select>
              : <span className="text-xs text-slate-500">{set}</span>}
            {YAWS.map((y) => <span key={y}>{thumb(c.sets[set][y])}</span>)}
          </div>); })}
      </div>
    </div>);
}
