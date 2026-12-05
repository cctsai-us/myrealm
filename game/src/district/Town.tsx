// 商業區 town (owner 12-05): real streets + buildings from the server. Near the center (Metros area.lod 'full' layer) every
// building is the full cute kit, merged per style and part (a few draw calls); farther ones are plain boxes with windows.
// A building with `model` (glb asset id) is that glb, 1 : 1 in metres (doc/glb_building_guide.md); the kit stands in while it loads or if it fails.
import { Component, Suspense, useMemo, type ReactNode } from 'react';   // build once; glb loading / failure
import { useGLTF } from '@react-three/drei';
import type { ThreeEvent } from '@react-three/fiber';                     // click events                              // glb loader, cached per URL
import * as THREE from 'three';                                         // meshes
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';   // many parts -> one geometry
import { board, cuteParts, stripes, type Part, type Style } from './cuteKit';   // the parts
import type { Lot, Town as T } from './town';
import type { Rules } from './layout';
import type { Look } from './Scene';
import { lang } from '../i18n';                                          // the sign's language
import { windowMaterial } from './windowMaterial';                      // far boxes: walls with windows

const norm = (g: THREE.BufferGeometry) => { const n = g.index ? g.toNonIndexed() : g;   // one format for every part, so they merge
  Object.keys(n.attributes).forEach((a) => { if (!['position', 'normal', 'uv'].includes(a)) n.deleteAttribute(a); }); n.clearGroups(); return n; };

type K = { r: Rules; look: Look & { styles: Style[] }; fullM: number; vacant: string;
  onLot?: (id: string) => void; onFocus?: (L: Lot) => void };   // onLot: click (Metros 預覽); onFocus: double click = look at it up close

const last = { id: '', t: 0 };                                       // the last tap: what was hit, when
export const tap = (id: string, ms: number, double: () => void) => {  // a tap; the second on the same thing within ms = double
  const now = performance.now();
  if (last.id === id && now - last.t <= ms) { last.t = 0; double(); }   // double: act; reset so a 3rd tap starts over
  else { last.id = id; last.t = now; } };                               // first tap: remember it
const picker = (lots: Lot[], k: number, ms: number, onLot?: (id: string) => void, onFocus?: (L: Lot) => void) => (e: ThreeEvent<MouseEvent>) => {
  const p = e.point.clone().divideScalar(k);                            // metres -> cells
  const L = lots.find((L) => { const dx = p.x - L.x, dz = p.z - L.z, c = Math.cos(L.rot), s = Math.sin(L.rot);   // into the building's own frame
    return Math.abs(dx * c - dz * s) <= L.w / 2 + 0.05 && Math.abs(dx * s + dz * c) <= L.d / 2 + 0.05; });   // inside its footprint
  if (!L) return; e.stopPropagation();                                  // a building was hit: nothing behind it reacts
  onLot?.(L.id);                                                        // single click: as before (the admin's glb panel)
  tap(L.id, ms, () => onFocus?.(L)); };                                // owner 12-05: our own timing (iPhone taps report no click count)

export default function Town({ town, r, look, fullM, vacant, onLot, onFocus }: { town: T } & K) {
  const roads = useMemo(() => {
    const g = town.roads.map((rd) => mergeGeometries(rd.pts.slice(1).map((b, i) => { const a = rd.pts[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]);   // each road = flat ribbon pieces
      return new THREE.PlaneGeometry(L + rd.w * 0.5, rd.w).rotateX(-Math.PI / 2).rotateY(-Math.atan2(b[1] - a[1], b[0] - a[0])).translate((a[0] + b[0]) / 2, 0.01, (a[1] + b[1]) / 2); })));
    const m = new THREE.Mesh(mergeGeometries(g), new THREE.MeshStandardMaterial({ color: look.street })); m.receiveShadow = true; return m; }, [town, look]);
  const kitLots = useMemo(() => town.lots.filter((L) => !L.model), [town]);   // glb buildings are drawn one by one below
  return (<><primitive object={roads} /><Kit lots={kitLots} r={r} look={look} fullM={fullM} vacant={vacant} onLot={onLot} onFocus={onFocus} />
    {town.lots.filter((L) => L.model).map((L) => { const one = <Kit lots={[L]} r={r} look={look} fullM={fullM} vacant={vacant} onLot={onLot} onFocus={onFocus} />;   // the kit stands in
      return <Fail key={L.id} fallback={one}><Suspense fallback={one}><Glb L={L} k={r.cell_m} ms={r.camera.double_tap_ms} onLot={onLot} onFocus={onFocus} /></Suspense></Fail>; })}</>);
}

function Glb({ L, k, ms, onLot, onFocus }: { L: Lot; k: number; ms: number; onLot?: (id: string) => void; onFocus?: (L: Lot) => void }) {   // ms: double-tap window                       // one glb building, 1 : 1 (metres -> cells)
  const { scene } = useGLTF(`/api/v1/assets/${L.model}?w=0`);           // the original file, downloaded once per id
  const obj = useMemo(() => { const o = scene.clone(true);              // one copy per building
    o.traverse((m: any) => { if (m.isMesh) m.castShadow = m.receiveShadow = true; }); return o; }, [scene]);
  return <group position={[L.x, 0, L.z]} rotation-y={L.rot} scale={1 / k}><primitive object={obj} onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onLot?.(L.id); tap(L.id, ms, () => onFocus?.(L)); }} /></group>;   // origin = foot centre, front +Z faces the road
}

class Fail extends Component<{ fallback: ReactNode; children: ReactNode }, { bad: boolean }> {   // a broken glb: the kit instead
  state = { bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  render() { return this.state.bad ? this.props.fallback : this.props.children; }
}

function Kit({ lots, r, look, fullM, vacant, onLot, onFocus }: { lots: Lot[] } & K) {   // cute kit near, window boxes far
  const objs = useMemo(() => {
    const k = r.cell_m, out: THREE.Object3D[] = [], buckets = new Map<string, THREE.BufferGeometry[]>(), m4 = new THREE.Matrix4(), one = new THREE.Object3D();
    const far: Record<number, Lot[]> = {};
    lots.forEach((L) => { if (Math.hypot(L.x, L.z) * k > fullM) { (far[L.style] ??= []).push(L); return; }   // far: a box
      const st = look.styles[L.style]; m4.compose(new THREE.Vector3(L.x, 0, L.z), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, L.rot, 0)), new THREE.Vector3(1 / k, 1 / k, 1 / k));
      const txt = L.sign?.text[lang()] ?? (L.leasing ? vacant : '');   // its own sign, else 招租中 when leasing, else none
      cuteParts(L.floors, L.w * k, L.d * k, look.floor_h * k, st, (p, g) => { if (p === 'sign' && !txt) return; const key = p === 'sign' ? `${L.style}:sign:${txt}:${L.sign?.bg ?? ''}:${L.sign?.fg ?? ''}` : `${L.style}:${p}`; buckets.set(key, [...(buckets.get(key) ?? []), norm(g).applyMatrix4(m4)]); }); });
    const mats = new Map<string, THREE.Material>();
    look.styles.forEach((st, i) => { const S = (c: string) => new THREE.MeshStandardMaterial({ color: c });
      const parts: Record<Part, THREE.Material> = { wall: S(st.wall), trim: S(st.trim), glass: new THREE.MeshStandardMaterial({ color: look.window, roughness: 0.1, metalness: 0.2 }),
        dark: S(look.lamp), leaf: S(look.tree), awn: new THREE.MeshStandardMaterial({ map: stripes(...st.awning) }), sign: new THREE.MeshBasicMaterial() };   // per text below
      (Object.keys(parts) as Part[]).forEach((p) => mats.set(`${i}:${p}`, parts[p])); });
    buckets.forEach((gs, key) => { const [s, p, txt, bg, fg] = key.split(':'), st = look.styles[+s];
      const mat = p === 'sign' ? new THREE.MeshBasicMaterial({ map: board(txt, bg || st.sign_bg, fg || st.sign_fg) }) : mats.get(key)!;   // one board per text + colours
      const mesh = new THREE.Mesh(mergeGeometries(gs), mat); mesh.castShadow = mesh.receiveShadow = !key.endsWith('sign'); out.push(mesh); });
    Object.entries(far).forEach(([s, ls]) => { const st = look.styles[+s];   // far boxes: one instanced mesh per style
      const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), windowMaterial(st.wall, look.floor_h, r.window_w, look.window, r.window_alpha, r.cell_m), ls.length);
      ls.forEach((L, i) => { const h = L.floors * look.floor_h; one.position.set(L.x, h / 2, L.z); one.rotation.set(0, L.rot, 0); one.scale.set(L.w, h, L.d); one.updateMatrix(); im.setMatrixAt(i, one.matrix); });
      im.castShadow = im.receiveShadow = true; out.push(im); });
    return out;
  }, [lots, r, look, fullM, vacant]);
  const hit = useMemo(() => picker(lots, r.cell_m, r.camera.double_tap_ms, onLot, onFocus), [lots, r, onLot, onFocus]);
  return <>{objs.map((o, i) => <primitive key={i} object={o} onClick={hit} />)}</>;
}
