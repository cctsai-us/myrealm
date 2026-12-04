// 商業區 center tower (owner 12-04): trunk + center_tiers flared sections + top + spire, all with windows.
import { useMemo } from 'react';                                             // build once
import * as THREE from 'three';                                              // geometry
import type { Building } from './layout';                                    // the center lot
import { windowMaterial } from './windowMaterial';                           // same windows as every building
type Props = { b: Building; h: number; tiers: number; color: string; floorH: number; winW: number; winColor: string; onPick: (b: Building) => void };

export default function CenterTower({ b, h, tiers, color, floorH, winW, winColor, onPick }: Props) {
  const parts = useMemo(() => {                                              // [geometry, y, turned 45°]
    const seg = (h * 0.56) / tiers, out: [THREE.BufferGeometry, number, boolean][] = [];   // the sections share 56% of the height
    let y = h * 0.3; out.push([new THREE.BoxGeometry(1.3, y, 1.3), y / 2, false]);   // the trunk: 30%
    for (let i = 0; i < tiers; i++) { out.push([new THREE.CylinderGeometry(0.66, 0.5, seg, 4), y + seg / 2, true]); y += seg; }   // wider at the top
    out.push([new THREE.BoxGeometry(0.5, h * 0.06, 0.5), y + h * 0.03, false]); y += h * 0.06;   // the top: 6%
    out.push([new THREE.CylinderGeometry(0.03, 0.05, h * 0.08, 6), y + h * 0.04, false]);       // the spire: 8%
    return out;
  }, [h, tiers]);
  const mat = useMemo(() => windowMaterial(color, floorH, winW, winColor), [color, floorH, winW, winColor]);
  return (
    <group position={[b.x + b.size / 2, 0, b.z + b.size / 2]} onClick={(e) => { e.stopPropagation(); onPick(b); }}>
      {parts.map(([g, y, turn], i) => <mesh key={i} geometry={g} material={mat} position-y={y} rotation-y={turn ? Math.PI / 4 : 0} castShadow receiveShadow />)}
    </group>);
}
