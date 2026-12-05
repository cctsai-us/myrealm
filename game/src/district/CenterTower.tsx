// 商業區 center tower (owner 12-04): trunk + center_tiers flared sections + top + spire, all with windows.
import { useMemo } from 'react';                                             // build once
import * as THREE from 'three';                                              // geometry
import type { Building } from './layout';                                    // the center lot
import { windowMaterial } from './windowMaterial';                           // same windows as every building
type Props = { b: Building; h: number; tiers: number; pct: number[]; color: string; floorH: number; winW: number; winColor: string; alpha: number; unit: number; onPick: (b: Building) => void };   // unit: metres per cell

export default function CenterTower({ b, h, tiers, pct, color, floorH, winW, winColor, alpha, unit, onPick }: Props) {
  const parts = useMemo(() => {                                              // [geometry, y, turned 45°]
    const [base, mid, top, spire] = pct.map((p) => p / 100);           // view.tower.parts_pct (Metros)
    const seg = (h * mid) / tiers, out: [THREE.BufferGeometry, number, boolean][] = [];   // the sections share their part of the height
    let y = h * base; out.push([new THREE.BoxGeometry(1.3, y, 1.3), y / 2, false]);   // the trunk: 30%
    for (let i = 0; i < tiers; i++) { out.push([new THREE.CylinderGeometry(0.66, 0.5, seg, 4), y + seg / 2, true]); y += seg; }   // wider at the top
    out.push([new THREE.BoxGeometry(0.5, h * top, 0.5), y + h * top / 2, false]); y += h * top;   // the top
    out.push([new THREE.CylinderGeometry(0.03, 0.05, h * spire, 6), y + h * spire / 2, false]);   // the spire
    return out;
  }, [h, tiers, pct]);
  const mat = useMemo(() => windowMaterial(color, floorH, winW, winColor, alpha, unit), [color, floorH, winW, winColor, alpha, unit]);
  return (
    <group position={[b.x + b.size / 2, 0, b.z + b.size / 2]} onClick={(e) => { e.stopPropagation(); onPick(b); }}>
      {parts.map(([g, y, turn], i) => <mesh key={i} geometry={g} material={mat} position-y={y} rotation-y={turn ? Math.PI / 4 : 0} castShadow receiveShadow />)}
    </group>);
}
