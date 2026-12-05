'use client';                                                        // WebGL in the browser
// Metros 預覽 (owner 12-04): the metro's 3D exactly as the player sees it (game/src/district, one copy), with the values
// typed on the Metros page but not saved yet (localStorage, updated live through the "storage" event).
import { useEffect, useMemo, useState } from 'react';                // state, layout once
import { api } from '@/lib/api';                                     // same-origin admin API
import DistrictCanvas from '../../../../../../../../../game/src/district/Canvas.web';   // the app's own 3D
import { layout } from '../../../../../../../../../game/src/district/layout';            // same layout as the app
import { fromView } from '../../../../../../../../../game/src/district/view';            // Metros params -> rules / look
import { t as gt } from '../../../../../../../../../game/src/i18n';                       // the game's own words (招租中 …)
import type { Bld } from '../../../../../../../../../game/src/district/town';            // 商業區 buildings
import GlbPanel from './GlbPanel';                                                       // click a building: its glb (owner 12-05)

const KEY = (m: string) => `metro_view_preview:${m}`;         // where the Metros page leaves its unsaved values
type D = { id: string; rules: any; terrain_m: number | null; view: any; weather: any; commerce: any[] };   // GET /admin/metros/{id}/preview

export default function Preview() {
  const metro = typeof window === 'undefined' ? '' : new URLSearchParams(location.search).get('metro') ?? '';   // ?metro=Q1867
  const [d, setD] = useState<D | null>(null), [draft, setDraft] = useState<any>(null), [msg, setMsg] = useState('');
  useEffect(() => {
    api<D>(`/metros/${metro}/preview`).then(setD).catch((e) => setMsg(e.message));   // as the player gets it
    const read = () => { const s = localStorage.getItem(KEY(metro)); setDraft(s ? JSON.parse(s) : null); };   // the page's values
    read(); window.addEventListener('storage', read); return () => window.removeEventListener('storage', read);   // live
  }, [metro]);
  const [blds, setBlds] = useState<Bld[]>([]);                      // 商業區 buildings, after the streets (owner 12-05)
  useEffect(() => { if (d) Promise.all(d.commerce.map((c) => api<{ buildings: Bld[] }>(`/commerce/${c.id}/buildings`))).then((xs) => setBlds(xs.flatMap((x) => x.buildings))).catch((e) => setMsg(e.message)); }, [d]);
  const [selId, setSelId] = useState<string | null>(null), sel = blds.find((b) => b.id === selId) ?? null;   // the clicked building
  const fresh = !!draft && !!d?.view && draft.updated_at === d.view.updated_at;   // the draft was made from the saved version now in the DB
  const stale = !!draft && !!d?.view && !fresh;                       // an old draft (e.g. a Metros page left open): not used (owner 12-05)
  const v = fresh ? draft : d?.view;                                  // unsaved values only when fresh, else the saved ones
  const rl = useMemo(() => (d && v ? fromView(v, d.rules) : null), [d, v]);   // as the app maps them
  const lay = useMemo(() => (d && rl ? layout(d.id, rl.r) : null), [d, rl]);   // same id = same town as the app
  if (msg) return <div className="p-4">{msg}</div>;
  if (!d || !lay || !v || !rl) return <div className="p-4">…</div>;
  return <div style={{ position: 'fixed', inset: 0 }}>
    <DistrictCanvas key={JSON.stringify(v)} id={d.id} vacant={gt('district_vacant')} commerce={d.commerce} blds={blds} lay={lay} r={rl.r} look={rl.look} heights={v.area.heights}
      terrainM={d.terrain_m} sky={{ lat: v.center.lat, lon: v.center.lon, w: d.weather, cam: v.camera, wx: v.weather, stars: [] }} onPick={() => {}} onLot={setSelId} />
    {stale && <div style={{ position: 'absolute', left: 12, top: 12, background: '#fff3b0', padding: '6px 10px', borderRadius: 8 }}>Metros 頁的草稿是舊版本，已改用存檔的值；請重新整理 Metros 頁</div>}
    {sel && <GlbPanel b={sel} blds={blds} floorH={rl.look.floor_h * rl.r.cell_m} onSaved={setBlds} onClose={() => setSelId(null)} />}</div>;
}
