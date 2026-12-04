// Real sky (owner 12-04): three.js physical sky (Preetham) with the sun at its real place for the metro's local time,
// haze from the live visibility; the fog takes the sky's own horizon colour, read from the GPU once a minute.
import { useFrame, useThree } from '@react-three/fiber';               // per frame; renderer, scene
import { useMemo, useRef } from 'react';                                // build once; handles
import * as THREE from 'three';                                         // vectors, render target
import { Sky as PSky } from 'three/examples/jsm/objects/Sky.js';        // Preetham sky shader (three.js)
import { light } from './light';                                        // sun / moon / lux (owner 12-04)
import type { SkyIn } from './Scene';                                   // metro centre, live weather, camera params
type Props = SkyIn & { far: number };                                   // + the camera's far plane

const BR = 0.0116;                                                       // Rayleigh extinction at 550 nm, 1/km (clear air)
export const turbidity = (vis_m: number) => Math.min(20, Math.max(1, 3.912 / (vis_m / 1000) / BR));   // Koschmieder: β = 3.912/V; T = β/β_R; Sky's range 1..20

export default function Sky({ lat, lon, w, cam, far }: Props) {
  const { gl, scene, camera } = useThree();
  const sky = useMemo(() => { const s = new PSky(); s.scale.setScalar(far * 0.9); return s; }, [far]);   // inside the far plane
  const rt = useMemo(() => new THREE.WebGLRenderTarget(1, 1), []), px = useMemo(() => new Uint8Array(4), []);   // 1-pixel probe
  const probe = useMemo(() => new THREE.PerspectiveCamera(1, 1, 0.1, far), [far]), last = useRef(-1);
  useFrame(() => {
    sky.position.copy(camera.position);                                  // follows the camera: never cut
    const min = Math.floor(Date.now() / 60000); if (min === last.current) return; last.current = min;   // once a minute
    const local = new Date(Date.now() + (w?.utc_offset_s ?? 0) * 1000 - new Date().getTimezoneOffset() * -60000);   // the metro's clock
    const L = light(lat, lon, new Date(), w?.cloud_cover ?? 0);         // real illuminance now
    const s = L.s.alt > 0 || L.moonLx === 0 ? L.s : L.m;                // night: the moon lights the same sky
    const u = sky.material.uniforms; u.sunPosition.value.setFromSphericalCoords(1, Math.PI / 2 - s.alt, Math.PI - s.az);
    gl.toneMappingExposure = cam.night_exposure + (1 - cam.night_exposure) * L.seen;   // eye adaptation: dark at night, never pitch black
    u.turbidity.value = w ? turbidity(w.visibility) : u.turbidity.value; // live haze (none = shader default)
    probe.position.copy(camera.position); probe.lookAt(camera.position.clone().add(new THREE.Vector3(Math.sin(s.az + Math.PI), 0, Math.cos(s.az + Math.PI))));   // horizon, away from the sun
    gl.setRenderTarget(rt); gl.render(sky, probe); gl.readRenderTargetPixels(rt, 0, 0, 1, 1, px); gl.setRenderTarget(null);   // the sky's horizon colour
    const c = new THREE.Color().setRGB(px[0] / 255, px[1] / 255, px[2] / 255, THREE.SRGBColorSpace);
    if (scene.fog) (scene.fog as THREE.Fog).color.copy(c); scene.background = c;   // fog = the sky's own colour: no seam
    void local;                                                          // shown on screen (Lights / clock), same instant
  });
  return <primitive object={sky} />;
}
