// Live weather on the town (owner 12-04): clouds from cloud_cover, moving with the real wind; rain from precipitation;
// lightning on thunderstorm codes (WMO 95-99). Data: Open-Meteo via the API; how it looks: Metros "weather" params. Metres.
import { Cloud, Clouds } from '@react-three/drei';                     // sprite clouds (light: phones)
import { useFrame } from '@react-three/fiber';                          // per frame
import { useMemo, useRef } from 'react';                                // build once; handles
import * as THREE from 'three';                                         // geometry, colours
export type Wx = { cloud_cover: number; precipitation: number; wind_speed_10m: number; wind_direction_10m: number; weather_code: number };
export type WxLook = { clouds_max: number; cloud_height_m: [number, number]; cloud_size_m: number; cloud_segments: number; wind_x: number;   // Metros weather group
  rain_max: number; rain_fall_mps: number; rain_len_m: number; rain_color: string; rain_alpha: number; flash_every_s: [number, number]; flash_s: number; flash_power: number };

const puff = () => { const c = document.createElement('canvas'); c.width = c.height = 64;   // soft round puff, drawn here (no CDN)
  const g = c.getContext('2d')!, r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  return c.toDataURL(); };

export default function Weather({ w, p, inM, outM, eye }: { w: Wx; p: WxLook; inM: number; outM: number; eye: [number, number, number] }) {   // eye: Metros camera.end_dir   // clouds only in the ring inM..outM (owner 12-04 "a")
  const R = outM;                                                       // rain still covers the whole ground
  const sx = eye[0] / eye[1], sz = eye[2] / eye[1];                    // per metre of height: how far toward the camera a cloud hides the ground
  const n = Math.round(p.clouds_max * w.cloud_cover / 100);             // clouds = cover share of the most
  const b = (w.wind_direction_10m + 180) * Math.PI / 180;               // blows TOWARD (Open-Meteo gives where it comes FROM)
  const v = new THREE.Vector3(Math.cos(b), 0, Math.sin(b)).multiplyScalar(w.wind_speed_10m / 3.6 * p.wind_x);   // km/h -> m/s; x north, z east
  const tex = useMemo(puff, []), clouds = useRef<(THREE.Group | null)[]>([]);   // one handle per cloud (each moves on its own)
  const spots = useMemo(() => Array.from({ length: n }, (_, i) => {   // where each cloud starts
    const a = i * 2.399963, u = (i * 0.618034) % 1;                     // golden angle; even spread 0..1
    const d = Math.sqrt(inM * inM + u * (outM * outM - inM * inM));     // even over the ring's area
    const h = p.cloud_height_m[0] + ((i * 0.381966) % 1) * (p.cloud_height_m[1] - p.cloud_height_m[0]);   // cloud height
    return [Math.cos(a) * d + h * sx, h, Math.sin(a) * d + h * sz] as const;   // the ground it covers (seen from the camera) is in the ring
  }), [n, inM, outM, p, sx, sz]);
  const drops = Math.round(p.rain_max * Math.min(1, w.precipitation / 10));   // rain_max at 10 mm/h and more
  const rain = useMemo(() => { const g = new THREE.BufferGeometry(), a = new Float32Array(drops * 6);
    for (let i = 0; i < drops; i++) { const x = (Math.random() - 0.5) * 2 * R, y = Math.random() * p.cloud_height_m[0], z = (Math.random() - 0.5) * 2 * R;
      a.set([x, y, z, x, y + p.rain_len_m, z], i * 6); }
    g.setAttribute('position', new THREE.BufferAttribute(a, 3)); return g; }, [drops, R, p]);
  const storm = w.weather_code >= 95, flash = useRef<THREE.AmbientLight>(null), next = useRef(0), on = useRef(0);
  useFrame(({ clock }, dt) => {
    clouds.current.forEach((g) => { if (!g) return; g.position.addScaledVector(v, dt);   // drift with the real wind
      const ox = g.position.y * sx, oz = g.position.y * sz, qx = g.position.x - ox, qz = g.position.z - oz;   // the ground spot it covers, seen from the camera
      const d = Math.hypot(qx, qz), s = d > outM ? -0.9999 : d < inM ? -inM / d * 1.0001 : 1;   // past the ground edge: back in upwind; over the town: out the other side
      g.position.x = qx * s + ox; g.position.z = qz * s + oz; });      // height kept
    if (drops) { const a = rain.attributes.position as THREE.BufferAttribute;   // fall; back to the cloud base at the ground
      for (let i = 0; i < a.count; i++) { let y = a.getY(i) - p.rain_fall_mps * dt; if (y < 0) y += p.cloud_height_m[0]; a.setY(i, y); } a.needsUpdate = true; }
    if (storm && flash.current) { const t = clock.getElapsedTime();
      if (t > next.current) { on.current = t + p.flash_s; next.current = t + p.flash_every_s[0] + Math.random() * (p.flash_every_s[1] - p.flash_every_s[0]); }
      flash.current.intensity = t < on.current ? p.flash_power : 0; }               // a flash lights everything for flash_s
  });
  return <>
    <group><Clouds texture={tex} limit={Math.max(1, n * 8)} material={THREE.MeshLambertMaterial}>   {/* lit by the real sun / sky */}
      {spots.map(([x, y, z], i) => <Cloud key={i} ref={(g) => { clouds.current[i] = g; }} seed={i + 1} position={[x, y, z]} bounds={[p.cloud_size_m, p.cloud_size_m / 4, p.cloud_size_m]}
        volume={p.cloud_size_m} segments={p.cloud_segments} />)}</Clouds></group>
    {drops > 0 && <lineSegments geometry={rain}><lineBasicMaterial color={p.rain_color} transparent opacity={p.rain_alpha} /></lineSegments>}
    {storm && <ambientLight ref={flash} intensity={0} />}
  </>;
}
