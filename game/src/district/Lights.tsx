// Sun, moon and sky light (owner 12-04): directions = their real places; strengths from light.ts; sky colour = Sky's probe.
import { useFrame, useThree } from '@react-three/fiber';               // once a minute; the scene's background
import { useRef } from 'react';                                         // light handles
import * as THREE from 'three';                                         // vectors, colours
import { light } from './light';                                        // lux from sun / moon / clouds
import type { SkyIn } from './Scene';                                   // metro centre, live weather, camera params

export default function Lights({ lat, lon, w, cam, R }: SkyIn & { R: number }) {
  const sunL = useRef<THREE.DirectionalLight>(null), moonL = useRef<THREE.DirectionalLight>(null), hemi = useRef<THREE.HemisphereLight>(null);
  const { scene } = useThree(), last = useRef(-1);
  useFrame(() => { const min = Math.floor(Date.now() / 60000); if (min === last.current || !sunL.current || !moonL.current || !hemi.current) return; last.current = min;   // once a minute
    const L = light(lat, lon, new Date(), w?.cloud_cover ?? 0), at = (p: { alt: number; az: number }) =>
      new THREE.Vector3().setFromSphericalCoords(R * 3, Math.PI / 2 - p.alt, Math.PI - p.az);   // same frame as the sky
    sunL.current.position.copy(at(L.s)); sunL.current.intensity = L.sunLx / L.lx;      // its share of today's light
    moonL.current.position.copy(at(L.m)); moonL.current.intensity = L.moonLx / L.lx;
    if (scene.background instanceof THREE.Color) hemi.current.color.copy(scene.background);   // the sky's colour (Sky's probe)
    hemi.current.intensity = 1 - (L.sunLx + L.moonLx) / L.lx + cam.sky_light;   // sky light (Metros: camera.sky_light)
  });
  return <><directionalLight ref={sunL} castShadow shadow-mapSize={[4096, 4096]} shadow-camera-left={-R * 2.5} shadow-camera-right={R * 2.5}
      shadow-camera-top={R * 2.5} shadow-camera-bottom={-R * 2.5} shadow-camera-far={R * 8} />
    <directionalLight ref={moonL} /><hemisphereLight ref={hemi} /></>;
}
