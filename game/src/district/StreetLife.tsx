// 商業區 street life (owner 12-04): trees + lamps on the sidewalks, moving cars, roof units; one InstancedMesh each.
import { useFrame } from '@react-three/fiber';                              // per-frame car moves
import { useMemo } from 'react';                                             // build once per input
import * as THREE from 'three';                                              // geometry, instancing
import { rng, type Block, type Rules } from './layout';                     // blocks from cityBlocks(); seeded random
import type { Look } from './Scene';                                         // colours
type Props = { id: string; blocks: Block[]; r: Rules; look: Look };
type Lane = { ax: 'x' | 'z'; at: number; from: number; len: number; dir: number; phase: number };

const many = (geo: THREE.BufferGeometry, color: string, n: number, place: (o: THREE.Object3D, i: number) => void, flat = false) => {
  const m = new THREE.InstancedMesh(geo, new THREE.MeshStandardMaterial({ color, flatShading: flat }), n), o = new THREE.Object3D();
  for (let i = 0; i < n; i++) { o.position.set(0, 0, 0); o.scale.set(1, 1, 1); o.rotation.set(0, 0, 0); place(o, i); o.updateMatrix(); m.setMatrixAt(i, o.matrix); }
  m.castShadow = m.receiveShadow = true; return m; };                       // one draw call for all of them

export default function StreetLife({ id, blocks, r, look }: Props) {
  const { parts, cars, lanes } = useMemo(() => {
    const rnd = rng(id + ':life'), trees: number[][] = [], lamps: number[][] = [], lanes: Lane[] = [];
    blocks.forEach((k) => { const L = k.lay, zs = L.streetZ.concat([L.d]), near = Math.max(Math.abs(k.dx), Math.abs(k.dz)) <= r.traffic_rings;
      const onZ = (z: number) => zs.some((s) => z > s - 0.1 && z < s + 1.1), onX = (x: number) => L.streetX.some((s) => x > s - 0.1 && x < s + 1.1);
      L.streetX.forEach((x) => { for (let z = 0.5; z < L.d + 1; z += r.tree_every) if (!onZ(z)) trees.push([k.ox + x + 0.1, k.oz + z], [k.ox + x + 0.9, k.oz + z]);
        for (let z = 1.2; z < L.d + 1; z += r.lamp_every) if (!onZ(z)) lamps.push([k.ox + x + 0.06, k.oz + z]);
        if (near) for (let c = 0; c < r.cars_per_street; c++) lanes.push({ ax: 'z', at: k.ox + x + (c % 2 ? 0.35 : 0.65), from: k.oz, len: L.d + 1, dir: c % 2 ? 1 : -1, phase: rnd() * (L.d + 1) }); });
      zs.forEach((z) => { for (let x = 0.5; x < L.w; x += r.tree_every) if (!onX(x)) trees.push([k.ox + x, k.oz + z + 0.1], [k.ox + x, k.oz + z + 0.9]);
        if (near) for (let c = 0; c < r.cars_per_street; c++) lanes.push({ ax: 'x', at: k.oz + z + (c % 2 ? 0.35 : 0.65), from: k.ox, len: L.w, dir: c % 2 ? 1 : -1, phase: rnd() * L.w }); }); });
    const roofs = blocks.flatMap((k) => k.lay.buildings.filter((b) => b.kind !== 'center').map((b) => [k.ox + b.x + b.size / 2, b.floors * look.floor_h, k.oz + b.z + b.size / 2, b.size, b.kind === 'highrise' ? 1 : 0]));
    const tanks = roofs.filter((q) => q[4]), s = trees.map(() => 0.8 + rnd() * 0.5);   // towers get a water tank; tree sizes vary
    const parts = [
      many(new THREE.CylinderGeometry(0.025, 0.035, 0.16, 6), look.trunk, trees.length, (o, i) => o.position.set(trees[i][0], 0.08, trees[i][1])),
      many(new THREE.ConeGeometry(0.14, 0.34, 7), look.tree, trees.length, (o, i) => { o.scale.setScalar(s[i]); o.position.set(trees[i][0], 0.16 + 0.17 * s[i], trees[i][1]); }, true),
      many(new THREE.CylinderGeometry(0.012, 0.012, 0.3, 5), look.lamp, lamps.length, (o, i) => o.position.set(lamps[i][0], 0.15, lamps[i][1])),
      many(new THREE.BoxGeometry(0.2, 0.07, 0.14), look.roof, roofs.length, (o, i) => o.position.set(roofs[i][0] - 0.12 * roofs[i][3], roofs[i][1] + 0.035, roofs[i][2] + 0.1 * roofs[i][3])),
      many(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 10), look.roof, tanks.length, (o, i) => o.position.set(tanks[i][0] + 0.25, tanks[i][1] + 0.08, tanks[i][2] - 0.2))];
    const cars = new THREE.InstancedMesh(new THREE.BoxGeometry(0.14, 0.08, 0.26), new THREE.MeshStandardMaterial(), lanes.length);
    lanes.forEach((_, i) => cars.setColorAt(i, new THREE.Color(look.cars[i % look.cars.length]))); cars.castShadow = true;
    return { parts, cars, lanes };
  }, [id, blocks, r, look]);
  useFrame(({ clock }) => {                                                  // drive: each car loops inside its own block
    const o = new THREE.Object3D(), t = clock.getElapsedTime();
    lanes.forEach((l, i) => { const s = ((l.phase + t * r.car_speed * l.dir) % l.len + l.len) % l.len;
      if (l.ax === 'z') o.position.set(l.at, 0.05, l.from + s); else { o.position.set(l.from + s, 0.05, l.at); o.rotation.set(0, Math.PI / 2, 0); }
      o.updateMatrix(); cars.setMatrixAt(i, o.matrix); o.rotation.set(0, 0, 0); });
    cars.instanceMatrix.needsUpdate = true; });
  return (<>{parts.map((m, i) => <primitive key={i} object={m} />)}<primitive object={cars} /></>);
}
