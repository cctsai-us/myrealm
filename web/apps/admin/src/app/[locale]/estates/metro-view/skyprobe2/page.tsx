'use client';                                                        // WebGL in the browser
// TEMPORARY PROBE (owner 12-04 "0 MB"): the per-pixel sky (game/src/district/skyShader.ts) for Taipei at a given time.
// ?lat=&lon=&t=<ISO>&ne=<night_exposure>. Nothing downloaded. Removed after the probe.
import { Canvas } from '@react-three/fiber';                          // r3f
import { useEffect, useMemo, useState } from 'react';                 // client only
import * as THREE from 'three';                                       // shader material
import { AIR, SKY_GLSL, skyAt, sunAt } from '../../../../../../../../../game/src/district/skyShader';
import { sun } from '../../../../../../../../../game/src/district/sun';
import { STAR_LX, SUN_LX } from '../../../../../../../../../game/src/district/light';
const lum = (c: number[]) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

function World({ lat, lon, t, ne }: { lat: number; lon: number; t: Date; ne: number }) {
  const s = sun(lat, lon, t), d = [Math.sin(s.az) * Math.cos(s.alt), Math.sin(s.alt), -Math.cos(s.az) * Math.cos(s.alt)] as [number, number, number];   // x east, y up, -z north
  const S = sunAt(d), K = skyAt(d), Z = [0, 1, 0] as [number, number, number];
  const ref = lum(skyAt(Z)), E = lum(K);                               // the sky's brightness: now / sun overhead (what the eye adapts to)
  const ex = 2 ** ((1 - ne) * Math.log2(ref / Math.max(E, ref * STAR_LX / SUN_LX)));      // Metros night_exposure
  const mat = useMemo(() => new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, toneMapped: false, fragmentShader: SKY_GLSL,
    vertexShader: 'varying vec3 vDir; void main(){ vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    uniforms: { uSun: { value: new THREE.Vector3() }, uExposure: { value: 1 }, uKRlh: { value: new THREE.Vector3(...AIR.kRlh) }, uKMie: { value: AIR.kMie },
      uShRlh: { value: AIR.shRlh }, uShMie: { value: AIR.shMie }, uG: { value: AIR.g }, uISun: { value: AIR.iSun }, uRP: { value: AIR.rPlanet }, uRA: { value: AIR.rAtmos } } }), []);
  mat.uniforms.uSun.value.set(...d); mat.uniforms.uExposure.value = ex;
  (window as any).probe = { alt: s.alt * 180 / Math.PI, stops: Math.log2(ex), E, ref };
  const toward = (c: number[]) => new THREE.Color(...(c.map((x) => 1 - Math.exp(-x * ex)) as [number, number, number]));   // same tone curve as the sky
  return <>
    <mesh material={mat}><sphereGeometry args={[9000, 32, 16]} /></mesh>
    <directionalLight position={[d[0] * 5000, d[1] * 5000, d[2] * 5000]} color={toward(S)} intensity={Math.PI * Math.max(0, d[1])} />
    <hemisphereLight color={toward(K)} groundColor="#000000" intensity={Math.PI} />
    <mesh rotation-x={-Math.PI / 2}><planeGeometry args={[6000, 6000]} /><meshStandardMaterial color="#6a8f4e" /></mesh>
    {Array.from({ length: 60 }, (_, i) => <mesh key={i} position={[Math.floor(i / 10) * 300 - 750, 60 + (i % 7) * 20, -((i % 10) * 300 - 1200)]}>
      <boxGeometry args={[80, 120 + (i % 7) * 40, 80]} /><meshStandardMaterial color="#b9c2cc" /></mesh>)}
  </>;
}

export default function SkyProbe2() {
  const [q, setQ] = useState<URLSearchParams | null>(null);
  useEffect(() => setQ(new URLSearchParams(location.search)), []);   // client only
  if (!q) return null;
  return <div style={{ position: 'fixed', inset: 0, zIndex: 1000 }}><Canvas dpr={[1, 2]} gl={{ toneMapping: THREE.NoToneMapping }}
    camera={{ near: 1, far: 20000, fov: 50, position: [0, 400, 1500] }} onCreated={({ camera }) => camera.lookAt(0, 0, -1500)}>
    <World lat={Number(q.get('lat'))} lon={Number(q.get('lon'))} t={new Date(q.get('t') ?? Date.now())} ne={Number(q.get('ne') ?? 0.25)} /></Canvas></div>;
}
