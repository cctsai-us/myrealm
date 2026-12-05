// Cute custom building kit (owner 12-05 "cute custom buildings … own zhaopai"): one building from parts drawn in code (0 MB):
// shop front with glass + awning, horizontal and/or vertical signboard (text drawn on a canvas), balconies with plants,
// AC units, window frames, roof (flat + water tank / gable / garden). Metres. Every look value comes from `spec`.
import { useMemo } from 'react';                                        // build once per spec
import * as THREE from 'three';                                         // meshes, canvas textures
export type CuteSpec = { floors: number; w: number; d: number; floorH: number; wall: string; trim: string; awning: [string, string];
  roof: 'flat' | 'gable' | 'garden'; balcony: boolean; ac: boolean; sign: { text: string; bg: string; fg: string; vertical: boolean } | null };

function signTex(text: string, bg: string, fg: string, vertical: boolean) {   // the signboard face: text on a coloured board
  const c = document.createElement('canvas'), g = c.getContext('2d')!, n = [...text].length;
  c.width = vertical ? 128 : 128 * Math.max(3, n); c.height = vertical ? 128 * Math.max(3, n) : 128;
  g.fillStyle = bg; g.fillRect(0, 0, c.width, c.height); g.strokeStyle = fg; g.lineWidth = 10; g.strokeRect(8, 8, c.width - 16, c.height - 16);   // board + rim
  g.fillStyle = fg; g.font = 'bold 96px "Noto Sans TC", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  [...text].forEach((ch, i) => vertical ? g.fillText(ch, 64, 64 + i * 128 + (c.height - n * 128) / 2) : g.fillText(ch, c.width / 2 - (n - 1) * 64 + i * 128, 64));   // one character per cell
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return { t, w: c.width / 128, h: c.height / 128 };
}

function stripes(a: string, b: string) {                                // awning cloth
  const c = document.createElement('canvas'); c.width = 64; c.height = 8; const g = c.getContext('2d')!;
  for (let i = 0; i < 8; i++) { g.fillStyle = i % 2 ? b : a; g.fillRect(i * 8, 0, 8, 8); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.magFilter = THREE.NearestFilter; return t;
}

export default function CuteBuilding({ s, position = [0, 0, 0] }: { s: CuteSpec; position?: [number, number, number] }) {
  const H = s.floors * s.floorH, front = s.d / 2;                         // height; the street side is +z
  const m = useMemo(() => ({ wall: new THREE.MeshStandardMaterial({ color: s.wall }), trim: new THREE.MeshStandardMaterial({ color: s.trim }),
    glass: new THREE.MeshStandardMaterial({ color: '#9fd3ff', roughness: 0.1, metalness: 0.2 }), dark: new THREE.MeshStandardMaterial({ color: '#555b66' }),
    leaf: new THREE.MeshStandardMaterial({ color: '#6cc46a' }), awn: new THREE.MeshStandardMaterial({ map: stripes(...s.awning) }) }), [s]);
  const sign = useMemo(() => s.sign && signTex(s.sign.text, s.sign.bg, s.sign.fg, s.sign.vertical), [s]);
  const wins = Math.max(1, Math.floor(s.w / 2.4));                       // windows per floor on the front
  return <group position={position}>
    <mesh material={m.wall} position={[0, H / 2, 0]} castShadow receiveShadow><boxGeometry args={[s.w, H, s.d]} /></mesh>{/* the body */}
    <mesh material={m.glass} position={[0, s.floorH * 0.45, front + 0.02]}><planeGeometry args={[s.w * 0.8, s.floorH * 0.7]} /></mesh>{/* shop glass */}
    <mesh material={m.trim} position={[0, s.floorH * 0.35, front + 0.03]}><planeGeometry args={[1.1, s.floorH * 0.7]} /></mesh>{/* door */}
    <mesh material={m.awn} position={[0, s.floorH * 0.88, front + 0.6]} rotation-x={0.45}><planeGeometry args={[s.w * 0.9, 1.4]} /></mesh>{/* awning */}
    {Array.from({ length: s.floors - 1 }, (_, f) => Array.from({ length: wins }, (_, i) => {   // upper floors: framed windows (+ balcony, AC)
      const x = (i - (wins - 1) / 2) * (s.w / wins), y = (f + 1) * s.floorH + s.floorH * 0.55;
      return <group key={`${f}-${i}`}>
        <mesh material={m.trim} position={[x, y, front + 0.03]}><planeGeometry args={[1.5, 1.5]} /></mesh>
        <mesh material={m.glass} position={[x, y, front + 0.05]}><planeGeometry args={[1.2, 1.2]} /></mesh>
        {s.balcony && i % 2 === 0 && <><mesh material={m.trim} position={[x, y - 0.85, front + 0.5]}><boxGeometry args={[1.9, 0.12, 1]} /></mesh>
          <mesh material={m.leaf} position={[x - 0.5, y - 0.6, front + 0.8]}><sphereGeometry args={[0.3, 8, 6]} /></mesh></>}
        {s.ac && i % 2 === 1 && <mesh material={m.dark} position={[x + 0.9, y - 0.5, front + 0.3]}><boxGeometry args={[0.8, 0.5, 0.5]} /></mesh>}
      </group>; }))}
    {sign && !s.sign!.vertical && <mesh position={[0, s.floorH * 1.05, front + 0.9]}><planeGeometry args={[Math.min(s.w * 0.85, sign.w * 0.9), 0.9]} />
      <meshBasicMaterial map={sign.t} /></mesh>}{/* horizontal board over the shop */}
    {sign && s.sign!.vertical && <mesh position={[s.w / 2 - 0.4, s.floorH + sign.h * 0.45, front + 0.9]} rotation-y={Math.PI / 2}>
      <planeGeometry args={[0.9, sign.h * 0.9]} /><meshBasicMaterial map={sign.t} side={THREE.DoubleSide} /></mesh>}{/* Taiwan-style upright board */}
    {s.roof === 'flat' && <mesh material={m.dark} position={[s.w * 0.25, H + 0.8, 0]}><cylinderGeometry args={[0.7, 0.7, 1.6, 12]} /></mesh>}{/* water tank */}
    {s.roof === 'gable' && <mesh material={m.trim} position={[0, H + 0.3, -s.d / 2 - 0.2]} castShadow>{/* pitched roof: a triangle pushed along the depth */}
      <extrudeGeometry args={[new THREE.Shape([new THREE.Vector2(-s.w / 2 - 0.4, 0), new THREE.Vector2(s.w / 2 + 0.4, 0), new THREE.Vector2(0, s.w * 0.4)]), { depth: s.d + 0.4, bevelEnabled: false }]} /></mesh>}
    {s.roof === 'garden' && Array.from({ length: 5 }, (_, i) => <mesh key={i} material={m.leaf} position={[(i - 2) * s.w / 6, H + 0.5, ((i * 7) % 3 - 1) * s.d / 4]}>
      <sphereGeometry args={[0.7, 8, 6]} /></mesh>)}{/* roof garden */}
    <mesh material={m.trim} position={[0, H + 0.15, 0]}><boxGeometry args={[s.w + 0.3, 0.3, s.d + 0.3]} /></mesh>{/* roof edge */}
  </group>;
}
