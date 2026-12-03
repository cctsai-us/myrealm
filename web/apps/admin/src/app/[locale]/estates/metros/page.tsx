'use client';                                                        // runs in the browser (state, clicks)
// 我的莊園 › 都市管理 (owner 12-02). Tab 1: one row per metro, its landmarks as labels in one cell, ✕ removes one
// (kept in metros.json as removed). 提案 queues a Wikidata -> Gemma run (worker/metro.py).
import { useCallback, useEffect, useState } from 'react';            // state + load on open
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 我的莊園 › 都市管理
import WorldMap, { type Focus, type Pin } from '@/components/WorldMap';   // 世界地圖 tab (owner 12-02)

type Names = Record<string, string>;                                 // {zh_tw, zh_cn, ja, en}
type Landmark = { id: string; name: Names; desc: Names; fame: number; height_m: number | null; photo: string; removed: boolean; gen?: boolean;   // gen: in the 2.5D column
                 lat: number | null; lon: number | null; pin?: { lat: number; lon: number; at: number } | null };   // pin: exact Wikidata lat/lon
type Metro = { id: string; name: Names; country: string; population: number; fame: number; picked: boolean; landmarks: Landmark[]; lat: number | null; lon: number | null };
type Data = { metros: Metro[]; updated_at: number };                 // shape of controller/metro.data()
type SortKey = 'metro' | 'country' | 'population' | 'landmarks' | 'gen' | 'picked';   // sortable columns (owner 12-02)
type Status = { queued: number; running: null | { state: string; done: number; total: number; current: string; started_at: number } };   // controller/metro.status()

export default function MetrosPage() {
  const t = useTranslations('metros');                               // page labels
  const m = useTranslations('menu');                                 // breadcrumb = the menu labels
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (name keys)
  const [d, setD] = useState<Data>({ metros: [], updated_at: 0 });   // what the API holds
  const [msg, setMsg] = useState('');                                // last result / error
  const [showRemoved, setShowRemoved] = useState(false);             // removed labels hidden unless asked
  const nm = (n: Names) => n[lang] || n.en || '';                    // page language, English when Wikidata has none
  const loc = lang.replace('_', '-');                                // zh_tw -> zh-tw (Intl)
  const country = (cc: string) => { try { return new Intl.DisplayNames([loc], { type: 'region' }).of(cc) ?? cc; } catch { return cc; } };   // browser's own country names, page language
  const [tab, setTab] = useState<'table' | 'map'>('table');          // 都市 × 地標 | 世界地圖
  const [focus, setFocus] = useState<Focus>(null);                   // city clicked in the map tab's table
  const [sort, setSort] = useState<{ k: SortKey; up: boolean }>({ k: 'population', up: false });   // default: biggest first
  const thumb = (u: string) => u.replace(/^http:/, 'https:') + '?width=400';   // Commons file URL -> 400px thumbnail (https)
  const pop = (x: Landmark) => (                                     // hover pop-up: photo + description
    <span className="pointer-events-none absolute left-0 top-full z-20 mt-1 hidden w-72 rounded border bg-white p-1 no-underline shadow-lg group-hover:block">   {/* shown on hover only */}
      {x.photo ? <img src={thumb(x.photo)} alt={nm(x.name)} loading="lazy" className="max-h-64 w-full rounded object-cover" /> : null}   {/* landmark photo; none = text only */}
      <span className="block px-1 pt-1 text-xs text-slate-600">{nm(x.desc)}</span>   {/* Gemma's description, page language */}
    </span>
  );

  const load = useCallback(() => {
    api<Data>('/metros').then(setD).catch((e) => setMsg((e as Error).message));   // the API's own error
  }, []);
  useEffect(() => { load(); }, [load]);                              // once when the page opens
  const [st, setSt] = useState<Status>({ queued: 0, running: null });   // 提案 state
  const poll = useCallback(() => {                                   // status; data too while a run is on
    api<Status>('/metros/status').then((s) => { setSt(s); if (s.running) load(); }).catch(() => {});
  }, [load]);
  useEffect(() => { poll(); const id = setInterval(poll, 5000); return () => clearInterval(id); }, [poll]);   // every 5 s
  const busy = st.queued > 0 || !!st.running;                        // owner 12-02: no second run while one waits or runs

  const call = async (path: string, body?: unknown, ok?: string) => {   // one write, then show the saved state
    try {
      const r = await api<Data & { queued?: string }>(path, { method: body === undefined ? 'POST' : 'PUT', body: body === undefined ? undefined : JSON.stringify(body) });
      if (r.metros) setD(r);                                         // saves return the whole data
      setMsg(ok ?? t('saved'));                                      // tell the operator
    } catch (e) { setMsg((e as Error).message); }
  };

  const val = (c: Metro, k: SortKey): string | number => k === 'metro' ? nm(c.name) : k === 'country' ? country(c.country)
    : k === 'population' ? c.population : k === 'landmarks' ? c.landmarks.filter((x) => !x.removed && !x.gen).length
    : k === 'gen' ? c.landmarks.filter((x) => x.gen).length : c.picked ? 1 : 0;   // what each column sorts by
  const rows = [...d.metros].sort((a, b) => {                        // the table's order
    const x = val(a, sort.k), y = val(b, sort.k);
    const r = typeof x === 'number' ? x - (y as number) : String(x).localeCompare(String(y), loc);   // numbers / names in the page language
    return sort.up ? r : -r;
  });
  const th = (k: SortKey, label: string, right = false) => (         // click = sort by it; again = reverse
    <th className={`cursor-pointer whitespace-nowrap p-2 hover:text-slate-800 ${right ? 'text-right' : ''}`}
      onClick={() => setSort((s) => ({ k, up: s.k === k ? !s.up : k === 'metro' || k === 'country' }))}>   {/* names A-Z first, numbers biggest first */}
      {label}{sort.k === k ? (sort.up ? ' ▲' : ' ▼') : ''}</th>);

  const mapTab = () => {                                             // 世界地圖: map + list on the right (owner 12-02), the table below
    const pins: (Pin & { cc: string; city: string; lat: number; lon: number })[] = d.metros.flatMap((c) => c.landmarks.filter((x) => x.gen && x.pin).map((x) => (
      { id: x.id, lat: x.pin!.lat, lon: x.pin!.lon, label: nm(x.name), sub: `${nm(c.name)}, ${country(c.country)}`, cc: c.country, city: nm(c.name) })));
    const groups = new Map<string, Map<string, typeof pins>>();      // country › city › pins
    for (const p of pins) {
      const cn = country(p.cc); if (!groups.has(cn)) groups.set(cn, new Map());
      const g = groups.get(cn)!; g.set(p.city, [...(g.get(p.city) ?? []), p]);
    }
    return (
      <div className="flex gap-3">
        <div className="min-w-0 flex-1"><WorldMap pins={pins} focus={focus} zoomIn={t('zoom_in')} zoomOut={t('zoom_out')} /></div>
        <aside className="max-h-[70vh] w-64 shrink-0 space-y-2 overflow-y-auto text-sm">   {/* right: countries › cities › landmarks */}
          {pins.length === 0 && <p className="text-slate-400">{t('map_empty')}</p>}
          {[...groups.entries()].sort((a, b) => a[0].localeCompare(b[0], loc)).map(([cn, cities]) => (
            <div key={cn}><div className="font-semibold">{cn}</div>
              {[...cities.entries()].map(([city, ps]) => (
                <div key={city} className="ml-2"><div className="text-slate-600">{city}</div>
                  {ps.map((p) => <button key={p.id} onClick={() => setFocus({ lat: p.lat, lon: p.lon, n: Date.now() })}   // centre the map on it
                    className="ml-2 block text-left hover:underline">📍 {p.label}</button>)}
                </div>))}
            </div>))}
        </aside>
      </div>);
  };

  return (
    <div className="space-y-3">
      <Breadcrumbs items={[{ label: m('my_estates') }, { label: m('metros') }]} />   {/* 後台 › 我的莊園 › 都市管理 */}
      <div className="flex gap-2 border-b text-sm">                    {/* tabs */}
        {(['table', 'map'] as const).map((k) => (
          <button key={k} onClick={() => setTab(k)} className={`px-3 py-1.5 ${tab === k ? 'border-b-2 border-slate-800' : 'text-slate-500'}`}>{t(k === 'table' ? 'tab_table' : 'tab_map')}</button>))}
      </div>
      <div className="flex items-center gap-3 text-sm">
        <button disabled={busy} className="rounded bg-slate-800 px-3 py-1.5 text-white disabled:cursor-not-allowed disabled:opacity-40"
          onClick={() => call('/metros/propose', undefined, t('queued')).then(poll)}>{t('propose')}</button>   {/* queue a run; grey while busy */}
        <span className="text-slate-700">{st.running ? t('st_running', { done: st.running.done, total: st.running.total, city: st.running.current })
          : st.queued ? t('st_queued') : t('st_idle')}</span>          {/* 狀態 */}
        <label className="flex items-center gap-1"><input type="checkbox" checked={showRemoved} onChange={(e) => setShowRemoved(e.target.checked)} />{t('show_removed')}</label>
        <span className="text-slate-500">{msg}</span>                 {/* last result */}
      </div>
      {tab === 'map' && mapTab()}                                     {/* 世界地圖 */}
      <table className="w-full border-collapse bg-white text-sm">
        <thead><tr className="border-b text-left text-slate-500">
          {th('metro', t('col_metro'))}{th('country', t('col_country'))}{th('population', t('col_population'), true)}
          {th('landmarks', t('col_landmarks'))}{th('gen', t('col_gen'))}<th className="whitespace-nowrap p-2">{t('col_pin')}</th>{th('picked', t('col_picked'))}
        </tr></thead>
        <tbody>
          {d.metros.length === 0 && <tr><td colSpan={7} className="p-4 text-center text-slate-400">{t('empty')}</td></tr>}{/* before the first run */}
          {rows.map((c) => (                                           // sorted rows
            <tr key={c.id} className="border-b align-top">
              <td className="whitespace-nowrap p-2 font-medium">{/* metro name; on the map tab a click centres the map on it */}
                {tab === 'map' && c.lat != null && c.lon != null
                  ? <button className="text-left text-sky-700 hover:underline" onClick={() => setFocus({ lat: c.lat!, lon: c.lon!, n: Date.now() })}>{nm(c.name)}</button>
                  : nm(c.name)}</td>
              <td className="whitespace-nowrap p-2">{/* country name from the ISO code */}{country(c.country)}</td>
              <td className="whitespace-nowrap p-2 text-right tabular-nums">{c.population.toLocaleString()}</td>
              <td className="p-2">{/* every landmark as a label */}<div className="flex flex-wrap gap-1.5">
                {c.landmarks.filter((x) => !x.gen && (showRemoved || !x.removed)).map((x) => (   // the 2.5D ones sit in their own column
                  <span key={x.id} draggable={!x.removed} onDragStart={(e) => e.dataTransfer.setData('text/plain', `${c.id}|${x.id}`)}   // drag to the 2.5D column
                    className={`group relative inline-flex items-center gap-1 rounded-full border px-2 py-0.5 ${x.removed ? 'border-dashed text-slate-400 line-through' : 'bg-slate-50'}`}>
                    {nm(x.name)}{x.height_m ? <span className="text-xs text-slate-400">{x.height_m}m</span> : null}   {/* name + height when known */}
                    <button aria-label={x.removed ? t('restore') : t('remove')} className="ml-0.5 text-slate-400 hover:text-red-600"
                      onClick={() => call(`/metros/${c.id}/landmarks/${x.id}/removed`, { removed: !x.removed })}>{x.removed ? '↺' : '✕'}</button>   {/* ✕ removes, ↺ puts back */}
                    {pop(x)}
                  </span>
                ))}
              </div></td>
              <td className="min-w-48 p-2" onDragOver={(e) => e.preventDefault()}   // 2.5D column: drop target
                onDrop={(e) => { const [mid, lid] = e.dataTransfer.getData('text/plain').split('|');
                  if (mid === c.id && lid) call(`/metros/${c.id}/landmarks/${lid}/gen`, { gen: true }); }}>{/* same metro only */}
                <div className="flex flex-wrap gap-1.5">
                  {c.landmarks.some((x) => x.gen) ? c.landmarks.filter((x) => x.gen).map((x) => (
                    <span key={x.id} className="group relative inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5">
                      {nm(x.name)}
                      <button aria-label={t('remove')} className="ml-0.5 text-slate-400 hover:text-red-600"
                        onClick={() => call(`/metros/${c.id}/landmarks/${x.id}/gen`, { gen: false })}>✕</button>{/* back to the landmark cell */}
                      {pop(x)}
                    </span>
                  )) : <span className="text-xs text-slate-400">{t('drop_here')}</span>}
                </div>
              </td>
              <td className="p-2"><div className="flex flex-wrap gap-1.5">{/* 圖釘: only landmarks in 2.5D 生成 */}
                {c.landmarks.filter((x) => x.gen).map((x) => (
                  <button key={x.id} title={x.pin ? `${x.pin.lat.toFixed(5)}, ${x.pin.lon.toFixed(5)}` : t('pin_make')}   // hover: exact lat/lon
                    className={`whitespace-nowrap rounded-full border px-2 py-0.5 ${x.pin ? 'border-red-300 bg-red-50' : 'border-dashed text-slate-500'}`}
                    onClick={() => call(`/metros/${c.id}/landmarks/${x.id}/pin`, { pin: !x.pin })}>📍 {nm(x.name)}</button>))}{/* click: make / remove */}
              </div></td>
              <td className="p-2"><input type="checkbox" checked={c.picked} onChange={(e) => call(`/metros/${c.id}/picked`, { picked: e.target.checked })} />{/* 選用 */}</td>
            </tr>
          ))}
        </tbody>
      </table>                                                           {/* both tabs (owner 12-02: the table on the map page too) */}
    </div>
  );
}
