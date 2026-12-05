// Real stars (owner 12-04 "B"): every star of the Yale Bright Star Catalogue (GET /player/stars) at its real place for this
// city and minute; brightness from its magnitude in lux, through the same exposure and tone curve as the sky (fades by day).
import { useFrame, useThree } from '@react-three/fiber';               // per frame; camera, canvas size
import { useEffect, useMemo, useRef } from 'react';                     // once; handles
import * as THREE from 'three';                                         // points
import { SUN_LX } from './light';                                       // sunlight overhead (lux)
export type Star = { ra_deg: number; dec_deg: number; mag: number; bv: number | null };
const R = Math.PI / 180, MAG0_LX = 2.54e-6;                             // degrees -> radians; lux of a magnitude-0 star (published zero point)

function bvRgb(bv: number | null): [number, number, number] {          // B−V -> colour (Ballesteros 2012 temperature, then a blackbody fit)
  if (bv === null) return [1, 1, 1];                                    // no colour measured: white
  const T = 4600 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62));   // kelvin (Ballesteros 2012)
  const t = T / 100, c = (x: number) => Math.min(1, Math.max(0, x / 255));   // Tanner Helland's blackbody -> sRGB fit
  const r = t <= 66 ? 255 : 329.698727446 * Math.pow(t - 60, -0.1332047592);
  const g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * Math.pow(t - 60, -0.0755148492);
  const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
  return [c(r), c(g), c(b)];
}

export default function Stars({ stars, lat, lon, ex, sunUnit, k }: { stars: Star[]; lat: number; lon: number; ex: number; sunUnit: number; k: number }) {
  // ex: Atmo's exposure; sunUnit: the sky shader's value of sunlight overhead; k: share the clouds let through
  const { camera, size } = useThree(), pts = useRef<THREE.Points>(null), last = useRef(-1);
  const geo = useMemo(() => { const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(stars.length * 3), 3));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(stars.length * 3), 3)); return g; }, [stars]);
  useEffect(() => () => geo.dispose(), [geo]);
  const paint = () => {                                                 // colours: brightness through the sky's tone curve
    const cam = camera as THREE.PerspectiveCamera, px = cam.fov * R / size.height;   // one screen pixel, radians
    const c = geo.attributes.color as THREE.BufferAttribute;
    stars.forEach((s, i) => { const L = MAG0_LX * 10 ** (-0.4 * s.mag) / SUN_LX * sunUnit / (px * px) * k;   // the star's light in one pixel, sky units
      const v = 1 - Math.exp(-L * ex), [r, g, b] = bvRgb(s.bv); c.setXYZ(i, r * v, g * v, b * v); });
    c.needsUpdate = true; };
  useEffect(paint, [ex, k, sunUnit, size.height, stars]);               // exposure / clouds change once a minute
  useFrame(() => { if (!pts.current) return;
    pts.current.position.copy(camera.position);                         // the sky is infinitely far: centred on the eye
    const min = Math.floor(Date.now() / 60000); if (min === last.current) return; last.current = min;   // places: once a minute
    const d = Date.now() / 86400000 - 10957.5, lst = ((18.697374558 + 24.06570982441908 * d) % 24) * 15 + lon;   // local sidereal time, degrees (as moon.ts)
    const φ = lat * R, far = (camera as THREE.PerspectiveCamera).far * 0.9, p = geo.attributes.position as THREE.BufferAttribute;   // inside the far plane
    stars.forEach((s, i) => { const H = (lst - s.ra_deg) * R, dec = s.dec_deg * R;   // hour angle, declination
      const alt = Math.asin(Math.sin(φ) * Math.sin(dec) + Math.cos(φ) * Math.cos(dec) * Math.cos(H));
      const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(φ) - Math.sin(φ) * Math.cos(H));   // from north, clockwise
      p.setXYZ(i, Math.sin(az) * Math.cos(alt) * far, Math.sin(alt) * far, -Math.cos(az) * Math.cos(alt) * far); });   // x east, y up, -z north
    p.needsUpdate = true; geo.computeBoundingSphere(); });
  return <points ref={pts} geometry={geo} frustumCulled={false} renderOrder={-1}>
    <pointsMaterial size={1} sizeAttenuation={false} vertexColors blending={THREE.AdditiveBlending} depthWrite={false} transparent /></points>;   // one pixel each, added to the sky
}
