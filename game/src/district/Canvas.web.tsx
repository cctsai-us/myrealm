// 商業區 web Canvas (owner 12-04): loads the height PNG, fits the town on any screen, flies down from above, fog, shadows.
import { Canvas, useFrame, useThree } from '@react-three/fiber';          // canvas, per frame, camera
import { OrbitControls } from '@react-three/drei';                     // drag = turn, wheel / pinch = zoom
import { useEffect, useMemo, useRef } from 'react';                     // memo, handles
import * as THREE from 'three';                                         // vectors, fog
import Scene, { type Look, type SkyIn } from './Scene';                             // the shared scene
import type { Building, Heights, Layout, Rules } from './layout';
export type Props = { id: string; lay: Layout; r: Rules; look: Look; heights: { n: number; h: number[] } | null; terrainM: number | null; sky: SkyIn | null; onPick: (b: Building) => void;
  onReady?: () => void };                                             // the first frame is drawn (the map on top may fade out)

function Rig({ lay, look, r, onReady }: { lay: Layout; look: Look; r: Rules; onReady?: () => void }) {   // fit the district on screen, fly down once
  const { camera, scene, size } = useThree(), ctl = useRef<any>(null), t0 = useRef<number | null>(null), frames = useRef(0), done = useRef(false);
  const hMax = Math.max(...lay.buildings.map((b) => b.floors)) * look.floor_h;   // tallest building
  const { end, dist } = useMemo(() => { const cam = camera as THREE.PerspectiveCamera, v = cam.fov * Math.PI / 360;
    const hz = Math.atan(Math.tan(v) * size.width / size.height), rad = Math.hypot(lay.w / 2, lay.d / 2, hMax / 2);
    const dist = rad / Math.sin(Math.min(v, hz)) * 1.05;                // the narrower side decides
    return { dist, end: new THREE.Vector3(1, 0.9, 1).normalize().multiplyScalar(dist).add(new THREE.Vector3(0, hMax / 2, 0)) };
  }, [camera, size, lay, hMax]);
  useEffect(() => { scene.fog = new THREE.Fog(look.sky, dist * r.fog[0], dist * r.fog[1]); scene.background = new THREE.Color(look.sky); }, [scene, look, dist, r]);   // far blocks fade out; nothing behind is ever another colour
  useFrame(({ clock }) => { if (done.current) return;                  // the player drives after the flight
    frames.current += 1; const top = new THREE.Vector3(0.01, end.length() * 1.6, 0.01);   // start straight above
    if (frames.current === 1) { camera.position.copy(top); onReady?.(); return; }   // frame 1 (slow: shaders, 1,500 buildings) only shows
    if (t0.current === null) t0.current = clock.getElapsedTime();       // the clock starts on frame 2, never during the slow one
    const a = Math.min(1, (clock.getElapsedTime() - t0.current) / 1.4), e = a * a * (3 - 2 * a);   // 1.4 s, eased
    camera.position.lerpVectors(top, end, e); if (a >= 1) done.current = true; });   // always lands on the end
  return <OrbitControls makeDefault ref={ctl} target={[0, hMax / 2, 0]} maxPolarAngle={Math.PI / 2.2} minDistance={dist * 0.15} maxDistance={dist * 4} enableDamping />;
}

export default function DistrictCanvas({ id, lay, r, look, heights, terrainM, sky, onPick, onReady }: Props) {
  const t = useMemo<Heights | null>(() => (heights && terrainM ? { n: heights.n, size: terrainM, h: Uint16Array.from(heights.h) } : null), [heights, terrainM]);   // metres from the API
  const R = Math.max(lay.w, lay.d);                                     // district size: shadow area follows it
  return (
    <Canvas shadows camera={{ fov: 35, near: 0.1, far: 1000 }} style={{ flex: 1 }}>{/* ACES: the physical sky needs it; fog takes the sky's colour through the same pipeline */}
      {!sky && <><hemisphereLight intensity={0.6} /><directionalLight position={[R, R * 1.5, R * 0.5]} intensity={1.2} /></>}{/* no params yet: plain light */}
      <Scene id={id} lay={lay} r={r} look={look} t={t} sky={sky} far={1000} onPick={onPick} />{/* far = the camera's far plane above */}
      <Rig lay={lay} look={look} r={r} onReady={onReady} />
    </Canvas>);
}
