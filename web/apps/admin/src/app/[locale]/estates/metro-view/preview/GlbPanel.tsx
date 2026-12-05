'use client';
// Metros 預覽 › 自訂建築 glb (owner 12-05, doc/glb_building_guide.md): the clicked building; pick a glb → measured here
// (metres, 1 : 1) → old vs new size shown, neighbours it would cover listed → 確認寫入 = upload + PATCH + read back.
import { useState } from 'react';                                    // panel state
import * as THREE from 'three';                                      // measure the model
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';   // parse the glb in the browser
import { api } from '@/lib/api';                                     // same-origin admin API
import type { Bld } from '../../../../../../../../../game/src/district/town';   // a building (+ x, z metres)

type Plan = { buf: ArrayBuffer; name: string; w_m: number; d_m: number; floors: number; hits: string[] };   // waiting for 確認寫入

function rect(x: number, z: number, w: number, d: number, rotDeg: number): [number, number][] {   // footprint corners, metres
  const r = Math.PI - rotDeg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);   // same turn as the 3D (front +Z faces rot_deg)
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [x + a * w / 2 * c + b * d / 2 * s, z - a * w / 2 * s + b * d / 2 * c]);
}
function overlap(A: [number, number][], B: [number, number][]) {      // separating axis test
  for (const P of [A, B]) for (let k = 0; k < 4; k++) { const [ex, ez] = [P[(k + 1) % 4][0] - P[k][0], P[(k + 1) % 4][1] - P[k][1]];
    const a = A.map(([x, z]) => -ez * x + ex * z), b = B.map(([x, z]) => -ez * x + ex * z);
    if (Math.max(...a) <= Math.min(...b) || Math.max(...b) <= Math.min(...a)) return false; }
  return true;
}
const b64 = (buf: ArrayBuffer) => { let s = ''; const u = new Uint8Array(buf); for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
const f1 = (n: number) => n.toFixed(1);

export default function GlbPanel({ b, blds, floorH, onSaved, onClose }: { b: Bld; blds: Bld[]; floorH: number; onSaved: (bs: Bld[]) => void; onClose: () => void }) {
  const [plan, setPlan] = useState<Plan | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  async function pick(f: File) {                                     // measure only, nothing written
    setMsg(''); const buf = await f.arrayBuffer();
    try { const g = await new GLTFLoader().parseAsync(buf.slice(0), '');   // a copy: the parser may keep the buffer
      const s = new THREE.Box3().setFromObject(g.scene).getSize(new THREE.Vector3());   // metres (1 unit = 1 m)
      const n = { w_m: +f1(s.x), d_m: +f1(s.z), floors: Math.max(1, Math.round(s.y / floorH)) };   // floors = height ÷ floor height
      const me = rect(b.x, b.z, n.w_m, n.d_m, b.rot_deg);
      setPlan({ buf, name: f.name, ...n, hits: blds.filter((o) => o.id !== b.id && overlap(me, rect(o.x, o.z, o.w_m, o.d_m, o.rot_deg))).map((o) => o.id) });
    } catch (e) { setMsg(`讀不到這個 glb：${(e as Error).message}`); } }
  async function write(body: object, model: string | null) {         // PATCH, then read back
    await api(`/buildings/${b.id}`, { method: 'PATCH', body: JSON.stringify(body) });
    const back = (await api<{ buildings: Bld[] }>(`/commerce/${b.commerce}/buildings`)).buildings, me = back.find((x) => x.id === b.id);
    onSaved(back); setMsg(me && me.model === model ? '已寫入並讀回' : '讀回不符'); setPlan(null); }
  async function save() {                                            // 確認寫入
    if (!plan) return; setBusy(true);
    try { const a = await api<{ id: string }>('/assets/upload', { method: 'POST', body: JSON.stringify({ kind: 'media', filename: plan.name, data_b64: b64(plan.buf) }) });
      await write({ model: a.id, w_m: plan.w_m, d_m: plan.d_m, floors: plan.floors }, a.id);
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } }
  async function reset() { setBusy(true); try { await write({ model: null }, null); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } }   // 改回可愛建築
  return <div style={{ position: 'absolute', right: 12, top: 12, width: 300, background: '#fff', borderRadius: 10, padding: 12, boxShadow: '0 2px 10px #0003', fontSize: 14 }}>
    <div style={{ display: 'flex', justifyContent: 'space-between' }}><b>建築 {b.id}</b><button onClick={onClose}>✕</button></div>
    <div>樓層 {b.floors}・寬 {f1(b.w_m)} × 深 {f1(b.d_m)} m・{b.leasing ? '招租中' : '未招租'}</div>
    <div>模型：{b.model ?? '可愛建築'}</div>
    <label style={{ display: 'block', marginTop: 8 }}>上傳 glb：<input type="file" accept=".glb" disabled={busy} onChange={(e) => e.target.files?.[0] && pick(e.target.files[0])} /></label>
    {plan && <div style={{ marginTop: 8 }}>
      <div>寬 {f1(b.w_m)} → {f1(plan.w_m)} m・深 {f1(b.d_m)} → {f1(plan.d_m)} m・樓層 {b.floors} → {plan.floors}</div>
      {plan.hits.length > 0 && <div style={{ color: '#c01c28' }}>會壓到：{plan.hits.join('、')}</div>}
      <button disabled={busy} onClick={save} style={{ marginTop: 6 }}>確認寫入</button></div>}
    {b.model && <button disabled={busy} onClick={reset} style={{ marginTop: 8 }}>改回可愛建築</button>}
    {msg && <div style={{ marginTop: 6 }}>{msg}</div>}
  </div>;
}
