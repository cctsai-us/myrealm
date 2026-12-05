'use client';                                                        // WebGL in the browser
// TEMPORARY PROBE (owner 12-05 "cute custom buildings"): 3 sample buildings from game/src/district/CuteBuilding.tsx, daylight.
// The colours and texts here are sample values for the owner to pick from; nothing is saved. Removed after the probe.
import { Canvas } from '@react-three/fiber';                          // r3f
import { OrbitControls } from '@react-three/drei';                    // turn / zoom
import CuteBuilding, { type CuteSpec } from '../../../../../../../../../game/src/district/CuteBuilding';
const A: CuteSpec = { floors: 3, w: 8, d: 8, floorH: 3.2, wall: '#ffd6e0', trim: '#ffffff', awning: ['#ff7aa2', '#ffffff'], roof: 'garden', balcony: true, ac: false,
  sign: { text: '招租中', bg: '#fff3b0', fg: '#d94f70', vertical: false } };
const B: CuteSpec = { floors: 8, w: 9, d: 9, floorH: 3.2, wall: '#c8f0e0', trim: '#f7fff9', awning: ['#3fb58a', '#ffffff'], roof: 'flat', balcony: true, ac: true,
  sign: { text: '招租中', bg: '#d0453a', fg: '#ffffff', vertical: true } };
const C: CuteSpec = { floors: 2, w: 7, d: 7, floorH: 3.2, wall: '#fff0c8', trim: '#a0603a', awning: ['#f2a33a', '#fff7e0'], roof: 'gable', balcony: false, ac: true,
  sign: { text: '招租中', bg: '#3a6fd9', fg: '#ffffff', vertical: false } };
export default function Page() {
  return <div style={{ position: 'fixed', inset: 0, zIndex: 1000, background: '#bfe3ff' }}>
    <Canvas shadows camera={{ position: [18, 14, 30], fov: 40 }}>
      <hemisphereLight color="#ffffff" groundColor="#8aa070" intensity={1.6} />
      <directionalLight position={[20, 30, 25]} intensity={2.4} castShadow />
      <mesh rotation-x={-Math.PI / 2} receiveShadow><planeGeometry args={[200, 200]} /><meshStandardMaterial color="#9ad37a" /></mesh>
      <mesh rotation-x={-Math.PI / 2} position={[0, 0.01, 7]}><planeGeometry args={[60, 5]} /><meshStandardMaterial color="#8a8f99" /></mesh>
      <CuteBuilding s={A} position={[-11, 0, 0]} /><CuteBuilding s={B} position={[0, 0, 0]} /><CuteBuilding s={C} position={[10, 0, 0]} />
      <OrbitControls target={[0, 6, 0]} />
    </Canvas></div>;
}
