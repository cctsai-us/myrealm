'use client';                                                        // runs in the browser (state, clicks)
// 玩家 › 分配非時代女僕 (owner 12-02): 1 era, 2 count (default setting starting_maids), 3 tick maids or 隨機;
// ticked = held, always on top; 20 per page; a maid used in the game cannot be unticked. 確定 saves (PUT).
import { useEffect, useMemo, useState } from 'react';                // state, load per era, sorted list
import { useLocale, useTranslations } from 'next-intl';              // text from the locale files, page language
import { api } from '@/lib/api';                                     // same-origin admin API

type Names = Record<string, string>;                                 // {zh_tw, zh_cn, ja, en}
type Row = { id: string; name: Names; level: number; pic: string | null; held: boolean; can_untick: boolean;
            pics_set: number; pics_all: number };   // approved pictures: this player's set / every set
type View = { era: string; k: number; sets: number; default_count: number; maids: Row[] };    // controller/maid_assign.view()
const PER = 20;                                                      // owner 12-02: 20 per page

export default function StarterPicker({ playerId, era0, onClose }: { playerId: string; era0?: string; onClose: (changed: boolean) => void }) {
  const t = useTranslations('starters');                             // labels
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw
  const nm = (n?: Names | null) => (n && (n[lang] || n.zh_tw || n.zh || n.en)) || '';   // era names today are {zh} only
  const [eras, setEras] = useState<{ code: string; name: Names }[]>([]);   // eras with non-era maids
  const [era, setEra] = useState(era0 ?? '');                        // step 1
  const [v, setV] = useState<View | null>(null);                     // the era's list
  const [k, setK] = useState(0);                                     // step 2: picture set (0 = hers / set 1)
  const [count, setCount] = useState(5);                             // step 2 (replaced by the setting on load)
  const [ticked, setTicked] = useState<Set<string>>(new Set());      // step 3
  const [page, setPage] = useState(0);                               // 20 per page
  const [msg, setMsg] = useState('');                                // errors (e.g. used maid)

  useEffect(() => { api<{ code: string; name: Names }[]>('/starter-eras').then(setEras).catch((e) => setMsg(e.message)); }, []);
  useEffect(() => {                                                  // an era picked: its list, held ones ticked
    if (!era) return;
    setK(0); setV(null);                                             // a new era: her set again
    api<View>(`/players/${playerId}/starters?era=${encodeURIComponent(era)}`).then((r) => {
      setV(r); setK(r.k); setTicked(new Set(r.maids.filter((m) => m.held).map((m) => m.id))); setPage(0);
      setCount(r.maids.some((m) => m.held) ? r.maids.filter((m) => m.held).length : r.default_count);   // held count, else the default
    }).catch((e) => setMsg(e.message));
  }, [era, playerId]);
  const pickSet = (n: number) => {                                   // step 2: the list shows set n's heads and counts; ticks kept
    setK(n);
    api<View>(`/players/${playerId}/starters?era=${encodeURIComponent(era)}&k=${n}`).then((r) => setV({ ...r, maids: r.maids })).catch((e) => setMsg(e.message));
  };

  const rows = useMemo(() => !v ? [] : [...v.maids].sort((a, b) => Number(ticked.has(b.id)) - Number(ticked.has(a.id))), [v, ticked]);   // ticked on top
  const locked = (m: Row) => m.held && !m.can_untick;                // used in the game: stays ticked
  const toggle = (m: Row) => setTicked((s) => { const n = new Set(s); if (n.has(m.id)) { if (!locked(m)) n.delete(m.id); } else n.add(m.id); return n; });
  const random = () => {                                             // 隨機: keep locked ones, fill up to count at random
    if (!v) return;
    const keep = v.maids.filter(locked).map((m) => m.id);
    const pool = v.maids.filter((m) => !locked(m)).map((m) => m.id).sort(() => Math.random() - 0.5);
    setTicked(new Set([...keep, ...pool.slice(0, Math.max(0, count - keep.length))])); setPage(0);
  };
  const save = async () => {
    try {
      await api(`/players/${playerId}/starters`, { method: 'PUT', body: JSON.stringify({ era, k, ids: [...ticked] }) });
      onClose(true);                                                 // the list reloads its column
    } catch (e) { setMsg((e as Error).message); }                   // e.g. 已在遊戲中使用，不能刪除：…
  };
  const pages = Math.max(1, Math.ceil(rows.length / PER));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={() => onClose(false)}>
      <div className="max-h-[90vh] w-[640px] overflow-y-auto rounded bg-white p-4 text-sm shadow-xl" onClick={(e) => e.stopPropagation()}>
        <h2 className="mb-3 text-base font-semibold">{t('title')}</h2>
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <label>{t('era')} <select className="rounded border px-2 py-1" value={era} onChange={(e) => setEra(e.target.value)}>   {/* step 1 */}
            <option value="">—</option>{eras.map((e) => <option key={e.code} value={e.code}>{nm(e.name)}</option>)}</select></label>
          {v && <label>{t('set')} <select className="rounded border px-2 py-1" value={k} onChange={(e) => pickSet(Number(e.target.value))}>   {/* step 2 */}
            {Array.from({ length: v.sets }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}</select></label>}
          <label>{t('count')} <input type="number" min={1} className="w-16 rounded border px-2 py-1" value={count}
            onChange={(e) => setCount(Math.max(1, Number(e.target.value) || 1))} /></label>   {/* step 2 */}
          <button disabled={!v} className="rounded border px-3 py-1 disabled:opacity-40" onClick={random}>{t('random')}</button>   {/* step 3b */}
          <span className="text-slate-500">{t('ticked', { n: ticked.size })}</span>
        </div>
        {v && <table className="w-full border-collapse">
          <tbody>{rows.slice(page * PER, page * PER + PER).map((m) => (
            <tr key={m.id} className={`border-b ${ticked.has(m.id) ? 'bg-amber-50' : ''}`}>
              <td className="w-8 p-1.5"><input type="checkbox" checked={ticked.has(m.id)} disabled={locked(m) || (!ticked.has(m.id) && ticked.size >= count)} onChange={() => toggle(m)} />{/* step 3a */}</td>
              <td className="w-12 p-1.5">{m.pic ? <img src={m.pic} alt="" className="h-10 w-10 rounded-full object-cover object-top" /> : null}</td>
              <td className="p-1.5">{nm(m.name)}</td><td className="p-1.5 text-slate-500">Lv.{m.level}</td>
              <td className={`p-1.5 text-xs ${m.pics_set ? 'text-slate-600' : 'text-red-600'}`}>{/* 0 in her set = no picture in the game */}
                {t('pics', { set: m.pics_set, all: m.pics_all })}</td>
              <td className="p-1.5 text-xs text-slate-400">{locked(m) ? t('used') : ''}{/* why it cannot be unticked */}</td>
            </tr>))}</tbody>
        </table>}
        {v && pages > 1 && <div className="mt-2 flex items-center justify-center gap-2">
          <button disabled={page === 0} className="px-2 disabled:opacity-30" onClick={() => setPage(page - 1)}>‹</button>
          <span>{page + 1} / {pages}</span>
          <button disabled={page >= pages - 1} className="px-2 disabled:opacity-30" onClick={() => setPage(page + 1)}>›</button></div>}
        {msg && <p className="mt-2 text-red-600">{msg}</p>}
        <div className="mt-3 flex justify-end gap-2">
          <button className="rounded border px-3 py-1.5" onClick={() => onClose(false)}>{t('cancel')}</button>
          <button disabled={!v || ticked.size !== count} className="rounded bg-slate-800 px-3 py-1.5 text-white disabled:opacity-40" onClick={save}>{t('save')}</button>
        </div>
      </div>
    </div>
  );
}
