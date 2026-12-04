'use client';                                                        // runs in the browser (state, clicks)
// 我的莊園 › 都市管理 (owner 12-02). Tab 1: one row per metro, its landmarks as labels in one cell, ✕ removes one
// (kept in metros.json as removed). 提案 queues a Wikidata -> Gemma run (worker/metro.py).
import { useCallback, useEffect, useState } from 'react';            // state + load on open
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 我的莊園 › 都市管理
import WorldMap, { type Focus, type Pin } from '@/components/WorldMap';   // 世界地圖 tab (owner 12-02)

type Names = Record<string, string>;                                 // {zh_tw, zh_cn, ja, en}
type Landmark = { id: string; name: Names; desc: Names; fame: number; height_m: number | null; photo: string; photo_at?: number | null; gen_keep?: string | null; gen_lawn?: string | null; removed: boolean; gen?: boolean;   // gen: in the 2.5D column
                 lat: number | null; lon: number | null; pin?: { lat: number; lon: number; at: number } | null; image?: string | null };   // pin: exact Wikidata lat/lon; image: the picked 2.5D picture (asset id)
type Metro = { id: string; name: Names; country: string; population: number; fame: number; picked: boolean; landmarks: Landmark[]; lat: number | null; lon: number | null; top_at?: number | null; estate_area?: Area | null };   // top_at: 📌 time, null = not pinned
type Data = { metros: Metro[]; updated_at: number };                 // shape of controller/metro.data()
type SortKey = 'metro' | 'country' | 'population' | 'landmarks' | 'gen' | 'picked';   // sortable columns (owner 12-02)
type Area = { r1_km: number; r2_km: number; max_alt_m: number };   // 莊園範圍 (owner 12-03)
type Pic = { id: string; url: string; created_at: number };          // one 2.5D result (media pool)
type GenSt = Record<string, { state: 'none' | 'queued' | 'running' | 'done' | 'failed'; error: string | null; pictures: Pic[]; image: string | null }>;   // per landmark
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

  const call = async (path: string, body?: unknown, ok?: string, method?: string) => {   // one write, then show the saved state
    try {
      const r = await api<Data & { queued?: string }>(path, { method: method ?? (body === undefined ? 'POST' : 'PUT'), body: body === undefined ? undefined : JSON.stringify(body) });   // DELETE for [x]
      if (r.metros) setD(r);                                         // saves return the whole data
      setMsg(ok ?? t('saved'));                                      // tell the operator
    } catch (e) { setMsg((e as Error).message); }
  };

  const val = (c: Metro, k: SortKey): string | number => k === 'metro' ? nm(c.name) : k === 'country' ? country(c.country)
    : k === 'population' ? c.population : k === 'landmarks' ? c.landmarks.filter((x) => !x.removed && !x.gen).length
    : k === 'gen' ? c.landmarks.filter((x) => x.gen).length : c.picked ? 1 : 0;   // what each column sorts by
  const rows = [...d.metros].sort((a, b) => {                        // the table's order
    if (!!a.top_at !== !!b.top_at) return a.top_at ? -1 : 1;         // 📌 pinned above unpinned (owner 12-03)
    if (a.top_at && b.top_at) return a.top_at - b.top_at;            // earlier pin first
    const x = val(a, sort.k), y = val(b, sort.k);
    const r = typeof x === 'number' ? x - (y as number) : String(x).localeCompare(String(y), loc);   // numbers / names in the page language
    return sort.up ? r : -r;
  });
  const [defaults, setDefaults] = useState<Partial<Area>>({});      // setting estate_area_rules: placeholders of the 3 boxes
  useEffect(() => { api<{ value: Area }>('/settings/estate_area_rules').then((r) => setDefaults(r.value)).catch(() => {}); }, []);   // once
  const [area, setArea] = useState<Record<string, Record<string, string>>>({});   // typed numbers per metro (before 存)
  const [tried, setTried] = useState<Record<string, string>>({});    // 試抽 result per metro
  const AK = ['r1_km', 'r2_km', 'max_alt_m'] as const;               // the 3 boxes
  const saveArea = (c: Metro) => { const a = area[c.id] ?? {};        // 3 boxes -> body; all empty = default
    const v = AK.map((k) => a[k] ?? String(c.estate_area?.[k] ?? ''));
    call(`/metros/${c.id}/estate_area`, v.every((x) => x === '') ? null : { r1_km: +v[0], r2_km: +v[1], max_alt_m: +v[2] })
      .then(() => setArea((s) => ({ ...s, [c.id]: {} }))); };         // saved: boxes show the stored values
  const tryArea = (c: Metro) => api<{ points: { lat: number; lon: number; alt_m: number; km: number }[] }>(`/metros/${c.id}/estate_area/try`)
    .then((r) => setTried((t) => ({ ...t, [c.id]: r.points.map((p) => `${p.km}km·${p.alt_m}m`).join('、') })))
    .catch((e) => setTried((t) => ({ ...t, [c.id]: (e as Error).message })));   // e.g. 這個國家還沒有地形資料
  const genRows = rows.filter((c) => c.landmarks.some((x) => x.gen && !x.removed));   // 世界地圖 tab: only metros with 2.5D picks (owner 12-03)
  const genKey = genRows.map((c) => c.id).join(',');                 // reload the statuses when this set changes
  const [gs, setGs] = useState<Record<string, GenSt>>({});           // per metro: per landmark state + pictures
  const [big, setBig] = useState<{ url: string; id: string; metro: string; lid: string } | null>(null);   // picture shown large (+ whose)
  const loadGen = useCallback((ids: string[]) => ids.forEach((id) => api<GenSt>(`/metros/${id}/gen25d/status`)
    .then((s) => setGs((g) => ({ ...g, [id]: s }))).catch(() => {})), []);   // one call per row
  useEffect(() => { if (tab !== 'map' || !genKey) return; const ids = genKey.split(','); loadGen(ids);
    const i = setInterval(() => loadGen(ids), 5000); return () => clearInterval(i); }, [tab, genKey, loadGen]);   // every 5 s on the map tab
  const gen = (id: string) => call(`/metros/${id}/gen25d`, undefined, t('gen_queued')).then(() => loadGen([id]));   // 產生 2.5D
  const [photo, setPhoto] = useState<Record<string, string>>({});   // pasted URL per landmark (before 存)
  const [hint, setHint] = useState<Record<string, { keep: string; lawn: string }>>({});   // 2.5D 設定 typed per landmark (before 存)
  const genTable = () => (                                           // 世界地圖 tab's list (owner 12-03): 2.5D landmarks, state, results, button
    <table className="w-fit border-collapse bg-white text-sm"><thead><tr className="border-b text-left text-slate-500">
      <th className="p-2">{t('col_metro')}</th><th className="p-2">{t('col_country')}</th><th className="p-2">{t('col_gen')}</th><th className="p-2"></th></tr></thead>
      <tbody>
        {genRows.length === 0 && <tr><td colSpan={4} className="p-4 text-center text-slate-400">{t('map_empty')}</td></tr>}
        {genRows.map((c) => { const busyRow = Object.values(gs[c.id] ?? {}).some((v) => v.state === 'queued' || v.state === 'running');   // one batch at a time per row
          return <tr key={c.id} className="border-b align-top">
            <td className="whitespace-nowrap p-2 font-medium"><button className="text-sky-700 hover:underline"
              onClick={() => c.lat != null && c.lon != null && setFocus({ lat: c.lat, lon: c.lon, n: Date.now() })}>{nm(c.name)}</button>{/* centre the map */}</td>
            <td className="whitespace-nowrap p-2">{country(c.country)}</td>
            <td className="space-y-2 p-2">{c.landmarks.filter((x) => x.gen && !x.removed).map((x) => { const s = gs[c.id]?.[x.id];   // one line per 2.5D landmark
              return <div key={x.id} className="flex items-center gap-2">
                <span className="w-44 shrink-0">{nm(x.name)}</span>
                {x.photo ? <a href={x.photo} target="_blank" rel="noreferrer"><img src={thumb(x.photo)} alt="" className="h-10 w-14 rounded border object-cover" /></a> : null}   {/* the photo 2.5D starts from */}
                {photo[x.id] === undefined
                  ? <button className="whitespace-nowrap rounded border px-1 text-xs" onClick={() => setPhoto((p) => ({ ...p, [x.id]: '' }))}>{t('photo_change')}</button>   // open the box
                  : <span className="flex gap-1"><input className="w-64 rounded border px-1 text-xs" placeholder="https://commons.wikimedia.org/…" value={photo[x.id]}
                      onChange={(e) => setPhoto((p) => ({ ...p, [x.id]: e.target.value }))} />   {/* paste here */}
                    <button className="rounded border px-1 text-xs" onClick={() => call(`/metros/${c.id}/landmarks/${x.id}/photo`, { url: photo[x.id] })
                      .then(() => setPhoto(({ [x.id]: _, ...p }) => p))}>{t('area_save')}</button></span>}   {/* 存, then close */}
                {x.photo_at ? <span className="whitespace-nowrap text-xs text-amber-700">{t('photo_owner')}</span> : null}   {/* 已換 */}
                {hint[x.id] === undefined
                  ? <button className="whitespace-nowrap rounded border px-1 text-xs"   // open the 2 boxes with the saved values
                      onClick={() => setHint((h) => ({ ...h, [x.id]: { keep: x.gen_keep ?? '', lawn: x.gen_lawn ?? '' } }))}>{t('gen_hint')}</button>
                  : <span className="flex gap-1">
                      <input className="w-40 rounded border px-1 text-xs" placeholder="both of its towers" value={hint[x.id].keep}   // 保留特徵
                        onChange={(e) => setHint((h) => ({ ...h, [x.id]: { ...h[x.id], keep: e.target.value } }))} />
                      <input className="w-48 rounded border px-1 text-xs" placeholder="long narrow strip of lawn" value={hint[x.id].lawn}   // 草地形狀
                        onChange={(e) => setHint((h) => ({ ...h, [x.id]: { ...h[x.id], lawn: e.target.value } }))} />
                      <button className="rounded border px-1 text-xs" onClick={() => call(`/metros/${c.id}/landmarks/${x.id}/gen_hint`, hint[x.id])
                        .then(() => setHint(({ [x.id]: _, ...h }) => h))}>{t('area_save')}</button></span>}   {/* 存, then close */}
                {x.gen_keep || x.gen_lawn ? <span className="whitespace-nowrap text-xs text-slate-500">{[x.gen_keep, x.gen_lawn].filter(Boolean).join('・')}</span> : null}   {/* saved hints */}
                <span className="w-24 shrink-0 text-xs text-slate-500">{t(`gen_${s?.state ?? 'none'}`)}{s?.error ? `（${s.error}）` : ''}</span>   {/* 未產圖／排隊中／產圖中／完成／失敗 */}
                {(s?.pictures ?? []).map((p) => <span key={p.id} className="relative inline-block">
                  <img src={`/api/v1/admin/assets/${p.id}/thumb?size=128&crop=fit`} alt="" onClick={() => setBig({ url: p.url, id: p.id, metro: c.id, lid: x.id })}   // click = large
                    className={`h-16 w-16 cursor-pointer rounded border object-contain ${s?.image === p.id ? 'ring-2 ring-amber-500' : ''}`} />   {/* gold ring = the landmark's image */}
                  <button className="absolute -right-1 -top-1 h-4 w-4 rounded-full bg-white text-[10px] leading-4 shadow"   // [x] (owner 12-04)
                    onClick={(e) => { e.stopPropagation(); if (confirm(t('pic_delete_q'))) call(`/metros/${c.id}/landmarks/${x.id}/pictures/${p.id}`, undefined, undefined, 'DELETE')
                      .then(() => loadGen([c.id])); }}>×</button></span>)}
              </div>; })}</td>
            <td className="p-2"><button disabled={busyRow} onClick={() => gen(c.id)}
              className="whitespace-nowrap rounded border px-2 py-1 disabled:cursor-not-allowed disabled:opacity-40">{t('gen_btn')}</button></td>
          </tr>; })}
      </tbody></table>);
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
      <Breadcrumbs />   {/* 後台 › 我的莊園 › 都市管理 */}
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
      {tab === 'map' ? genTable() : (<table className="w-full border-collapse bg-white text-sm">
        <thead><tr className="border-b text-left text-slate-500">
          {th('metro', t('col_metro'))}{th('country', t('col_country'))}{th('population', t('col_population'), true)}
          {th('landmarks', t('col_landmarks'))}{th('gen', t('col_gen'))}<th className="whitespace-nowrap p-2">{t('col_pin')}</th>{th('picked', t('col_picked'))}<th className="whitespace-nowrap p-2">{t('col_area')}</th>
        </tr></thead>
        <tbody>
          {d.metros.length === 0 && <tr><td colSpan={8} className="p-4 text-center text-slate-400">{t('empty')}</td></tr>}{/* before the first run */}
          {rows.map((c) => (                                           // sorted rows
            <tr key={c.id} className="border-b align-top">
              <td className="whitespace-nowrap p-2 font-medium"><button title={t(c.top_at ? 'unpin_top' : 'pin_top')} onClick={() => call(`/metros/${c.id}/top`, { top: !c.top_at })}
                className={`mr-1 ${c.top_at ? '' : 'opacity-25 hover:opacity-70'}`}>📌</button>{nm(c.name)}{/* solid = pinned; metro name */}</td>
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
              <td className="whitespace-nowrap p-2 text-xs">{AK.map((k) => <input key={k} inputMode="decimal" className="mr-1 w-12 rounded border px-1"   // 莊園範圍: r1 / r2 / max altitude
                placeholder={String(defaults[k] ?? '')} value={area[c.id]?.[k] ?? String(c.estate_area?.[k] ?? '')}
                onChange={(e) => setArea((s) => ({ ...s, [c.id]: { ...s[c.id], [k]: e.target.value } }))} />)}
                <button className="rounded border px-1" onClick={() => saveArea(c)}>{t('area_save')}</button>
                <button className="ml-1 rounded border px-1" onClick={() => tryArea(c)}>{t('area_try')}</button>
                {tried[c.id] ? <div className="mt-1 max-w-xs whitespace-normal text-slate-500">{tried[c.id]}</div> : null}</td>{/* 試抽 result */}
            </tr>
          ))}
        </tbody>
      </table>)}                                                         {/* 都市 × 地標 only; the map tab shows its 2.5D list (owner 12-03) */}
      {big ? <div onClick={() => setBig(null)} className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 bg-black/60">   {/* click outside = close */}
        <img src={big.url} alt="" className="max-h-[85vh] rounded bg-[repeating-conic-gradient(#ddd_0_25%,#fff_0_50%)] bg-[length:20px_20px]" />   {/* checkerboard shows the cut-out */}
        </div> : null}   {/* only one version (owner 12-04): the newest is the 地標圖 by itself, so no 設為地標圖 button */}
    </div>
  );
}
