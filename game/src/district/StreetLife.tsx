// 商業區 street life (owner 12-04, roads from town.ts 12-05): trees + lamps (+ light pools) along every road; one InstancedMesh
// each. Spacing: Metros street params. Units: cells. No cars (owner 12-05 "REMOVE THE CARS").
import { useFrame } from '@react-three/fiber';                              // per-frame car moves
import { useEffect, useMemo } from 'react';                                 // build once per input
import { NIGHT } from './windowMaterial';                                   // lamps + pools glow at night
import * as THREE from 'three';                                             // geometry, instancing
import { rng, type Rules } from './layout';                                 // seeded random
import type { Town } from './town';                                         // the roads
import type { Look } from './Scene';                                        // colours
type Props = { id: string; town: Town; r: Rules; look: Look };
export const FOCUS: { at: { x: number; z: number } | null } = { at: null };   // close look (owner 12-05): the building (cells); trees in front of it turn see-through
const GHOST = 0.25;                                                     // see-through trees' opacity

const ghost = (src: THREE.InstancedMesh) => {                           // a see-through copy, filled only with the trees in the way
  const mat = (src.material as THREE.MeshStandardMaterial).clone(); mat.transparent = true; mat.opacity = GHOST; mat.depthWrite = false;
  const m = new THREE.InstancedMesh(src.geometry, mat, src.count); m.count = 0; m.castShadow = false; return m; };

const segD = (px: number, pz: number, ax: number, az: number, bx: number, bz: number) => {   // point -> segment distance (cells)
  const dx = bx - ax, dz = bz - az, t = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(px - ax - t * dx, pz - az - t * dz); };

const many = (geo: THREE.BufferGeometry, color: string, n: number, place: (o: THREE.Object3D, i: number) => void, flat = false, mat?: THREE.Material) => {   // mat: a ready material (light pools)
  const m = new THREE.InstancedMesh(geo, mat ?? new THREE.MeshStandardMaterial({ color, flatShading: flat }), n), o = new THREE.Object3D();
  for (let i = 0; i < n; i++) { o.position.set(0, 0, 0); o.scale.set(1, 1, 1); o.rotation.set(0, 0, 0); place(o, i); o.updateMatrix(); m.setMatrixAt(i, o.matrix); }
  m.castShadow = m.receiveShadow = true; return m; };                       // one draw call for all of them

function along(pts: [number, number][], every: number, off: number, out: number[][], start = 0) {   // points every `every` cells, `off` to the side
  let carry = start;
  for (let i = 1; i < pts.length; i++) { const [a, b] = [pts[i - 1], pts[i]], L = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = -(b[1] - a[1]) / L, nz = (b[0] - a[0]) / L;
    for (let s = carry; s < L; s += every) { const t = s / L; out.push([a[0] + (b[0] - a[0]) * t + nx * off, a[1] + (b[1] - a[1]) * t + nz * off]); carry = s + every - L; }
    if (carry < 0) carry = 0; } }

export default function StreetLife({ id, town, r, look }: Props) {
  const { parts, lampMat, poolMat, trees, s, ghosts } = useMemo(() => {
    const rnd = rng(id + ':life'), trees: number[][] = [], lamps: number[][] = [];
    town.roads.forEach((rd) => { along(rd.pts, r.tree_every, rd.w / 2 + 0.12, trees); along(rd.pts, r.tree_every, -(rd.w / 2 + 0.12), trees, r.tree_every / 2);   // both sidewalks
      along(rd.pts, r.lamp_every, rd.w / 2 + 0.05, lamps);                  // one side
    });
    const s = trees.map(() => 0.8 + rnd() * 0.5);                           // tree sizes vary
    const parts = [
      many(new THREE.CylinderGeometry(0.025, 0.035, 0.16, 6), look.trunk, trees.length, (o, i) => o.position.set(trees[i][0], 0.08, trees[i][1])),
      many(new THREE.ConeGeometry(0.14, 0.34, 7), look.tree, trees.length, (o, i) => { o.scale.setScalar(s[i]); o.position.set(trees[i][0], 0.16 + 0.17 * s[i], trees[i][1]); }, true),
      many(new THREE.CylinderGeometry(0.012, 0.012, 0.3, 5), look.lamp, lamps.length, (o, i) => o.position.set(lamps[i][0], 0.15, lamps[i][1]))];
    const c = document.createElement('canvas'); c.width = c.height = 64;   // light pool: round, bright centre fading out (drawn here, no file)
    const g = c.getContext('2d')!, rg = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    rg.addColorStop(0, 'rgba(255,255,255,1)'); rg.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = rg; g.fillRect(0, 0, 64, 64);
    const poolMat = new THREE.MeshBasicMaterial({ color: look.lamp_light, map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false,
      blending: THREE.AdditiveBlending, opacity: NIGHT.glow.value });   // added onto the dark ground; Atmo sets the strength
    const pools = many(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), look.lamp, lamps.length,
      (o, i) => { o.position.set(lamps[i][0], 0.02, lamps[i][1]); o.scale.setScalar(r.lamp_every); }, false, poolMat);   // one per lamp, as wide as the lamp spacing
    pools.castShadow = pools.receiveShadow = false; parts.push(pools);   // light, not a thing
    const lampMat = parts[2].material as THREE.MeshStandardMaterial;     // the lamps
    lampMat.emissive.set(look.lamp_light); lampMat.emissiveIntensity = NIGHT.glow.value;   // glow in the light's colour
    const ghosts = [ghost(parts[0]), ghost(parts[1])]; parts.push(...ghosts);   // trunk, crown
    return { parts, lampMat, poolMat, trees, s, ghosts };
  }, [id, town, r, look]);
  const hid = useMemo(() => ({ key: '', idx: [] as number[] }), [parts]);   // the trees now see-through
  useFrame(({ camera }) => {                                               // close look: trees between the eye and the building
    const f = FOCUS.at, k = r.cell_m, cx = camera.position.x / k, cz = camera.position.z / k, idx: number[] = [];
    if (f) trees.forEach((t, i) => { if (segD(t[0], t[1], cx, cz, f.x, f.z) < 0.14 * s[i] + 0.05) idx.push(i); });   // crown radius + a little
    const key = idx.join(','); if (key === hid.key) return;              // nothing changed: no matrix work
    const m4 = new THREE.Matrix4(), zero = new THREE.Matrix4().makeScale(0, 0, 0);
    [0, 1].forEach((p) => { const solid = parts[p] as THREE.InstancedMesh, g = ghosts[p];
      hid.idx.forEach((i) => { g.getMatrixAt(hid.idx.indexOf(i), m4); solid.setMatrixAt(i, m4); });   // the old ones back to solid
      idx.forEach((i, j) => { solid.getMatrixAt(i, m4); g.setMatrixAt(j, m4); solid.setMatrixAt(i, zero); });   // the new ones: see-through copy, solid hidden
      g.count = idx.length; solid.instanceMatrix.needsUpdate = g.instanceMatrix.needsUpdate = true; });
    hid.key = key; hid.idx = idx; });
  useEffect(() => { NIGHT.pools.add(poolMat); return () => { NIGHT.pools.delete(poolMat); }; }, [poolMat]);   // Atmo reaches the pools while shown
  useEffect(() => { NIGHT.lamps.add(lampMat); return () => { NIGHT.lamps.delete(lampMat); }; }, [lampMat]);
  useFrame(() => { poolMat.opacity = NIGHT.glow.value; lampMat.emissiveIntensity = NIGHT.glow.value; });   // follow Atmo's dusk at once
  return (<>{parts.map((m, i) => <primitive key={i} object={m} />)}</>);
}
