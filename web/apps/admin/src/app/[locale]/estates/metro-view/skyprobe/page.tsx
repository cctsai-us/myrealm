'use client';                                                        // WebGL in the browser
// TEMPORARY PROBE (owner 12-04 "B"): @takram/three-atmosphere for Taipei at a given time; exposure from the light on the
// ground with ?ne= (camera.night_exposure). ?lat=&lon=&t=<ISO>&ne=. Removed after the probe.
import { Canvas, useFrame, useThree } from '@react-three/fiber';     // r3f
import { EffectComposer, ToneMapping } from '@react-three/postprocessing';   // post-process chain
import { AerialPerspective, Atmosphere, Sky, SkyLight, Stars, SunLight, type AtmosphereApi } from '@takram/three-atmosphere/r3f';
import { getSunLightColor, PrecomputedTexturesLoader, type PrecomputedTextures, type SkyLightProbe, type SunDirectionalLight } from '@takram/three-atmosphere';
import { Ellipsoid, Geodetic, radians } from '@takram/three-geospatial';      // lat/lon -> earth frame
import { useEffect, useLayoutEffect, useRef, useState } from 'react';   // client only; handles
import { ToneMappingMode } from 'postprocessing';                     // AgX
import * as THREE from 'three';                                       // vectors, colours
const SUN_LX = 128000, STAR_LX = 0.002;                               // same published values as game light.ts
const FILES: Record<string, string> = {                             // bundled by the build; served from the admin's own origin
  'transmittance.exr': new URL('../../../../../../../../node_modules/@takram/three-atmosphere/assets/transmittance.exr', import.meta.url).href,
  'scattering.exr': new URL('../../../../../../../../node_modules/@takram/three-atmosphere/assets/scattering.exr', import.meta.url).href,
  'irradiance.exr': new URL('../../../../../../../../node_modules/@takram/three-atmosphere/assets/irradiance.exr', import.meta.url).href,
  'higher_order_scattering.exr': new URL('../../../../../../../../node_modules/@takram/three-atmosphere/assets/higher_order_scattering.exr', import.meta.url).href,
  'stars.bin': new URL('../../../../../../../../node_modules/@takram/three-atmosphere/assets/stars.bin', import.meta.url).href };
const lum = (c: THREE.Color) => 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;   // Rec. 709 luminance

function World({ lat, lon, t, ne, tex }: { lat: number; lon: number; t: Date; ne: number; tex: PrecomputedTextures }) {
  const a = useRef<AtmosphereApi>(null), sunL = useRef<SunDirectionalLight>(null), skyL = useRef<SkyLightProbe>(null);
  const { camera, gl } = useThree(), pos = useRef(new THREE.Vector3()), up = useRef(new THREE.Vector3());
  useLayoutEffect(() => { if (!a.current) return;
    pos.current = new Geodetic(radians(lon), radians(lat), 0).toECEF();  // metro centre, ECEF metres
    Ellipsoid.WGS84.getNorthUpEastFrame(pos.current, a.current.worldToECEFMatrix);   // x north, y up, z east
    up.current = new THREE.Vector3(0, 1, 0).transformDirection(a.current.worldToECEFMatrix);   // local up in ECEF
    camera.position.set(-1500, 400, 0); camera.lookAt(1500, 0, 0); }, [lat, lon, camera]);
  useFrame(() => { const tx = a.current?.textures?.transmittanceTexture; if (!tx || !sunL.current || !skyL.current) return;
    const ref = lum(getSunLightColor(tx, pos.current, up.current));     // sun straight overhead: same for everyone
    const s = a.current!.sunDirection.dot(up.current);                 // sin(sun altitude)
    const E = lum(sunL.current.color) * Math.max(0, s) + (() => { const v = skyL.current!.sh.getIrradianceAt(new THREE.Vector3(0, 1, 0), new THREE.Vector3()); return lum(new THREE.Color(v.x, v.y, v.z)); })();
    const stops = (1 - ne) * Math.log2(ref / Math.max(E, ref * STAR_LX / SUN_LX));   // camera.night_exposure
    gl.toneMappingExposure = 2 ** stops; (window as any).probe = { ref, E, stops, alt: Math.asin(s) * 180 / Math.PI };
  });
  return <Atmosphere ref={a} date={t} textures={tex}>
    <Sky /><Stars data={FILES['stars.bin']} />
    <SunLight ref={sunL} /><SkyLight ref={skyL} />
    <mesh rotation-x={-Math.PI / 2}><planeGeometry args={[6000, 6000]} /><meshStandardMaterial color="#6a8f4e" /></mesh>
    {Array.from({ length: 60 }, (_, i) => <mesh key={i} position={[(i % 10) * 300 - 1200, 60 + (i % 7) * 20, Math.floor(i / 10) * 300 - 750]}>
      <boxGeometry args={[80, 120 + (i % 7) * 40, 80]} /><meshStandardMaterial color="#b9c2cc" /></mesh>)}
    <EffectComposer><AerialPerspective /><ToneMapping mode={ToneMappingMode.AGX} /></EffectComposer>
  </Atmosphere>;
}

function Loaded({ q }: { q: URLSearchParams }) {                     // precomputed textures from files: no GPU precompute on the phone
  const gl = useThree((s) => s.gl), [tex, setTex] = useState<PrecomputedTextures | null>(null);
  useEffect(() => { const m = new THREE.LoadingManager(); m.setURLModifier((u) => FILES[u.split('/').pop()!] ?? u);   // file name -> bundled URL
    new PrecomputedTexturesLoader({}, m).setType(gl).load('assets', setTex); }, [gl]);
  return tex ? <World lat={Number(q.get('lat'))} lon={Number(q.get('lon'))} t={new Date(q.get('t') ?? Date.now())} ne={Number(q.get('ne') ?? 0.25)} tex={tex} /> : null;
}

export default function SkyProbe() {
  const [q, setQ] = useState<URLSearchParams | null>(null);
  useEffect(() => setQ(new URLSearchParams(location.search)), []);   // client only
  if (!q) return null;
  return <div style={{ position: 'fixed', inset: 0 }}><Canvas dpr={[1, 2]} gl={{ toneMapping: 0 }} camera={{ near: 1, far: 1e7, fov: 50 }}>
    <Loaded q={q} /></Canvas></div>;
}
