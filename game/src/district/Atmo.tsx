// Real sky, zero download (owner 12-04 "0 MB"): the sky is computed on the GPU from the sun's real place (skyShader.ts,
// Rayleigh + Mie + the earth's shadow) into a small panorama once a minute; sun and sky light come from the same maths.
// Exposure follows the sky's brightness (Metros camera.night_exposure); clouds dim the sun (Kasten–Czeplak). No fog. Metres.
import { useFrame, useThree } from '@react-three/fiber';               // per frame; renderer, scene
import { useEffect, useMemo, useRef, useState } from 'react';           // once; handles; what stars / moon need
import * as THREE from 'three';                                         // render target, lights
import { cloud, litShare, nightGlow, STAR_LX, SUN_LX } from './light';                       // cloud cover -> light left; starlight floor
import { AIR, SKY_EQUIRECT, skyAt, sunAt } from './skyShader';         // the sky maths (GPU + JS)
import { NIGHT } from './windowMaterial';                               // city lights (windows, lamps)
import { sun } from './sun';                                            // the sun's real place (NOAA)
import Moon from './Moon';                                              // the real moon + moonlight
import Stars, { type Star } from './Stars';                             // the real stars (Yale BSC)
export type AtmoIn = { lat: number; lon: number; cover: number; nightExposure: number; R: number; stars: Star[]; litPct: [number, number]; onLoaded?: () => void };
type V = [number, number, number];
const lum = (c: number[]) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];   // Rec. 709 luminance
const W = 256, H = 128;                                                // panorama size: the sky has no fine detail

export default function Atmo({ lat, lon, cover, nightExposure, R, stars, litPct, onLoaded }: AtmoIn) {
  const { gl, scene } = useThree(), sunL = useRef<THREE.DirectionalLight>(null), hemi = useRef<THREE.HemisphereLight>(null), last = useRef(-1);
  const rt = useMemo(() => { const t = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType }); t.texture.mapping = THREE.EquirectangularReflectionMapping; return t; }, []);
  const quad = useMemo(() => new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ fragmentShader: SKY_EQUIRECT, depthTest: false,
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    uniforms: { uSun: { value: new THREE.Vector3() }, uExposure: { value: 1 }, uKRlh: { value: new THREE.Vector3(...AIR.kRlh) }, uKMie: { value: AIR.kMie },
      uShRlh: { value: AIR.shRlh }, uShMie: { value: AIR.shMie }, uG: { value: AIR.g }, uISun: { value: AIR.iSun }, uRP: { value: AIR.rPlanet }, uRA: { value: AIR.rAtmos } } })), []);
  const cam = useMemo(() => new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), []);
  const ref = useMemo(() => lum(skyAt([0, 1, 0])), []);                // the sky with the sun overhead: same for every player
  const fill = useMemo(() => { const d: V = [0, Math.SQRT1_2, Math.SQRT1_2], K = skyAt(d), S = sunAt(d);   // a daytime light (sun 45° up in the south): night fill (owner 12-05 "visible like during the day")
    const ex = 2 ** ((1 - nightExposure) * Math.log2(ref / Math.max(lum(K), ref * STAR_LX / SUN_LX)));
    const t = (c: number[]) => new THREE.Color(...(c.map((x) => 1 - Math.exp(-x * ex)) as V)); return { d, sun: t(S), sky: t(K) }; }, [ref, nightExposure]);
  const fSun = useRef<THREE.DirectionalLight>(null), fSky = useRef<THREE.HemisphereLight>(null);
  const sunUnit = useMemo(() => lum(sunAt([0, 1, 0])), []);           // sunlight overhead in sky units (= SUN_LX)
  const [now, setNow] = useState<{ ex: number; d: V; k: number } | null>(null);   // this minute's exposure, sun, clouds: for stars / moon
  useEffect(() => { onLoaded?.(); return () => { rt.dispose(); }; }, []);   // nothing to download: ready at once
  useFrame(() => { if (!sunL.current || !hemi.current) return;
    const min = Math.floor(Date.now() / 60000); if (min === last.current) return; last.current = min;   // once a minute
    const s = sun(lat, lon, new Date()), d: V = [Math.sin(s.az) * Math.cos(s.alt), Math.sin(s.alt), -Math.cos(s.az) * Math.cos(s.alt)];   // x east, y up, -z north
    const S = sunAt(d), K = skyAt(d), k = cloud(cover);                 // sunlight, sky light; share the clouds let through
    const ex = 2 ** ((1 - nightExposure) * Math.log2(ref / Math.max(lum(K), ref * STAR_LX / SUN_LX)));   // eyes adapt to the sky
    const m = quad.material as THREE.ShaderMaterial; m.uniforms.uSun.value.set(...d); m.uniforms.uExposure.value = ex;
    gl.setRenderTarget(rt); gl.render(quad, cam); gl.setRenderTarget(null); scene.background = rt.texture;   // the panorama behind everything
    const tone = (c: number[]) => new THREE.Color(...(c.map((x) => 1 - Math.exp(-x * ex)) as V));   // same tone curve as the sky
    sunL.current.position.set(d[0] * R * 3, d[1] * R * 3, d[2] * R * 3); sunL.current.color = tone(S);
    sunL.current.intensity = Math.PI * Math.max(0, d[1]) * k;             // the sun's height and the clouds
    hemi.current.color = tone(K); hemi.current.intensity = Math.PI;      // the sky's own light
    NIGHT.glow.value = nightGlow(s.alt); NIGHT.lit.value = litShare(litPct, min);   // city lights by the real dusk; this minute's lit share
    if (fSun.current && fSky.current) { fSun.current.intensity = Math.PI * Math.SQRT1_2 * NIGHT.glow.value; fSky.current.intensity = Math.PI * NIGHT.glow.value; }   // after dusk the town keeps its daytime light
    NIGHT.lamps.forEach((m) => { m.emissiveIntensity = NIGHT.glow.value; });   // street lamps
    NIGHT.pools.forEach((m) => { m.opacity = NIGHT.glow.value; });     // light pools: same dusk rule as windows and lamps
    setNow({ ex, d, k });                                               // stars and moon follow (once a minute)
  });
  return <><directionalLight ref={sunL} castShadow shadow-mapSize={[4096, 4096]} shadow-camera-left={-R * 2.5} shadow-camera-right={R * 2.5}
      shadow-camera-top={R * 2.5} shadow-camera-bottom={-R * 2.5} shadow-camera-far={R * 8} />
    <hemisphereLight ref={hemi} groundColor="#000000" />
    <directionalLight ref={fSun} color={fill.sun} intensity={0} position={[fill.d[0] * R * 3, fill.d[1] * R * 3, fill.d[2] * R * 3]} />{/* night fill: no shadows (phones) */}
    <hemisphereLight ref={fSky} color={fill.sky} groundColor="#000000" intensity={0} />
    {now && <Stars stars={stars} lat={lat} lon={lon} ex={now.ex} sunUnit={sunUnit} k={now.k} />}
    {now && <Moon lat={lat} lon={lon} ex={now.ex} sun={now.d} sunUnit={sunUnit} k={now.k} R={R} />}</>;
}
