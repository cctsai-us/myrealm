// 商業區 web Canvas (owner 12-04): loads the height PNG, fits the town on any screen, flies down from above; real sky (Atmo).
// World units = metres (the atmosphere needs them): the town (in cells) sits in a group scaled by cell_m.
import { Canvas, useFrame, useThree } from '@react-three/fiber';          // canvas, per frame, camera
import type { Bld, Commerce, Lot } from './town';                          // the 商業區 (server)
import { t as tr } from '../i18n';                                     // 返回
import { OrbitControls } from '@react-three/drei';                     // drag = turn, wheel / pinch = zoom
import { useEffect, useMemo, useRef, useState, type MutableRefObject, type RefObject } from 'react';                     // memo, handles
import * as THREE from 'three';                                         // vectors, fog
import Scene, { type Look, type SkyIn } from './Scene';
import { tap } from './Town';                                          // the shared double-tap timing
import { FOCUS } from './StreetLife';                                  // close look: trees in front turn see-through                             // the shared scene
import Atmo from './Atmo';                                             // sky, sun, stars, exposure
import Weather from './Weather';                                       // live clouds, rain, lightning
import type { Building, Heights, Layout, Rules } from './layout';
export type Props = { id: string; lay: Layout; r: Rules; look: Look; heights: { n: number; h: number[] } | null; terrainM: number | null; sky: SkyIn | null; vacant: string; commerce: Commerce[]; blds: Bld[]; onPick: (b: Building) => void; onLot?: (id: string) => void;   // onLot: a building clicked (Metros 預覽 only)
  onReady?: () => void };                                             // the first frame is drawn (the map on top may fade out)

type Box = [number, number, number, number];                          // metres: min x, min z, max x, max z (the 商業區)
type V = THREE.Vector3;
type Fx = { L: Lot; t: number; out: boolean; from?: V[]; to?: V[]; back?: V[] };   // the building looked at; t −1 = start next frame, −2 = arrived; out = flying back
function Rig({ lay, look, r, go, onReady, box, needle, north, focus, near }: { lay: Layout; look: Look; r: Rules; go: boolean; onReady?: () => void;
  box: Box; needle: RefObject<HTMLDivElement | null>; north: MutableRefObject<number | null>; focus: MutableRefObject<Fx | null>; near: Lot | null }) {   // focus / near: double-click close look   // compass: the needle to turn; north: reset start time   // go: the sky is loaded   // fit the district on screen, fly down once
  const { camera, size } = useThree(), ctl = useRef<any>(null), t0 = useRef<number | null>(null), frames = useRef(0), done = useRef(false);
  const k = r.cell_m, hMax = Math.max(...lay.buildings.map((b) => b.floors)) * look.floor_h * k;   // metres; tallest building
  const { end, dist } = useMemo(() => { const cam = camera as THREE.PerspectiveCamera, v = cam.fov * Math.PI / 360;
    const hz = Math.atan(Math.tan(v) * size.width / size.height), rad = Math.hypot(lay.w * k / 2, lay.d * k / 2, hMax / 2);
    const dist = rad / Math.sin(Math.min(v, hz)) * r.camera.margin;    // the narrower side decides; margin from Metros
    return { dist, end: new THREE.Vector3(...r.camera.end_dir).normalize().multiplyScalar(dist).add(new THREE.Vector3(0, hMax / 2, 0)) };
  }, [camera, size, lay, hMax, r]);
  useFrame(({ clock }) => { if (done.current || !go) return;          // wait for the sky: the map stays on top until then                  // the player drives after the flight
    frames.current += 1; const top = new THREE.Vector3(0.01, end.length() * r.camera.start_x, 0.01);   // start straight above
    if (frames.current === 1) { camera.position.copy(top); onReady?.(); return; }   // frame 1 (slow: shaders, 1,500 buildings) only shows
    if (t0.current === null) t0.current = clock.getElapsedTime();       // the clock starts on frame 2, never during the slow one
    const a = Math.min(1, (clock.getElapsedTime() - t0.current) / r.camera.fly_s), e = a * a * (3 - 2 * a);   // fly_s, eased
    camera.position.lerpVectors(top, end, e); if (a >= 1) done.current = true; });   // always lands on the end
  useFrame(({ clock }) => { const f = focus.current, c = ctl.current; if (!f || !c || f.t === -2) return;   // the close-look flight; −2 = arrived: the player drives
    if (f.t === -1) { f.t = clock.getElapsedTime(); f.from = [camera.position.clone(), (c.target as V).clone()];
      if (!f.out) { const h = f.L.floors * look.floor_h * k, mid = new THREE.Vector3(f.L.x * k, h / 2, f.L.z * k);   // its centre, metres
        const d = Math.hypot(f.L.w * k, h) / 2 / Math.sin((camera as THREE.PerspectiveCamera).fov * Math.PI / 360) * r.camera.margin;   // far enough to see the whole front + roof
        f.back ??= f.from; f.to = [mid.clone().add(new THREE.Vector3(Math.sin(f.L.rot), 0, Math.cos(f.L.rot)).multiplyScalar(d)).setY(r.camera.eye_m), mid]; }   // in front (+Z turned by rot), eye height
      else f.to = f.back; }                                              // flying back to where the player was
    const a = Math.min(1, (clock.getElapsedTime() - f.t) / r.camera.focus_s), e = a * a * (3 - 2 * a);   // focus_s, eased
    camera.position.lerpVectors(f.from![0], f.to![0], e); (c.target as V).lerpVectors(f.from![1], f.to![1], e);
    if (a >= 1) { if (f.out) focus.current = null; else f.t = -2; } });
  useFrame(({ clock }) => { const c = ctl.current; if (!c) return;
    if (near && camera.position.y < 0.3) camera.position.y = 0.3;     // up close: never under the ground
    const T = c.target as THREE.Vector3, x = Math.min(box[2], Math.max(box[0], T.x)), z = Math.min(box[3], Math.max(box[1], T.z));   // owner 12-05: two fingers never leave the 商業區
    if (!focus.current && (x !== T.x || z !== T.z || T.y !== hMax / 2)) { const dv = new THREE.Vector3(x - T.x, hMax / 2 - T.y, z - T.z); T.add(dv); camera.position.add(dv); }   // move both: same view, kept inside; target never under the ground
    if (north.current !== null) {                                    // compass pressed: turn back to north (camera south of the target)
      if (north.current < 0) north.current = clock.getElapsedTime();   // the turn starts on this frame
      const az = c.getAzimuthalAngle(), step = Math.min(1, (clock.getElapsedTime() - north.current) / 0.6);   // 0.6 s turn
      const to = az * (1 - step), off = camera.position.clone().sub(T), rr = Math.hypot(off.x, off.z);
      camera.position.set(T.x + Math.sin(to) * rr, camera.position.y, T.z + Math.cos(to) * rr); camera.lookAt(T); if (step >= 1) north.current = null; }
    if (needle.current) needle.current.style.transform = `rotateX(${Math.min(c.getPolarAngle(), 1)}rad) rotateZ(${c.getAzimuthalAngle()}rad)`; });   // the 3D compass follows the view; tilt kept ≤ 1 rad so it stays readable
  return <OrbitControls makeDefault ref={ctl} target={[0, hMax / 2, 0]} maxDistance={dist * r.camera.max_x} screenSpacePanning={false} enableDamping enablePan={!near}
    maxPolarAngle={near ? Math.PI - 0.05 : r.camera.polar_max_deg * Math.PI / 180}   // up close: from straight above down to the ground, looking up
    minDistance={near ? Math.hypot(near.w * k, near.d * k, near.floors * look.floor_h * k) / 2 : dist * r.camera.min_x}   // up close: never inside it
    mouseButtons={near ? { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE } : { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE }}
    touches={near ? { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_ROTATE } : { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE }} />;   // owner 12-05: map-like; up close one finger goes round it / up-down, two = closer / farther   // owner 12-05: like a map — one finger moves it, two fingers turn / tilt / zoom   // pan on the ground: the target stays at its height
}

export default function DistrictCanvas({ id, lay, r, look, heights, terrainM, sky, vacant, commerce, blds, onPick, onLot, onReady }: Props) {
  const [go, setGo] = useState(!sky);                                   // no sky params: start at once
  const t = useMemo<Heights | null>(() => (heights && terrainM ? { n: heights.n, size: terrainM, h: Uint16Array.from(heights.h) } : null), [heights, terrainM]);   // metres from the API
  const R = Math.max(lay.w, lay.d) * r.cell_m, far = (terrainM ?? R * 4) * 4;   // metres: shadow area; far plane past the ground
  const box = useMemo<Box>(() => { const p = commerce.flatMap((c) => c.layout.boundary);   // the 商業區's extent; none = the district
    return p.length ? [Math.min(...p.map((q) => q[0])), Math.min(...p.map((q) => q[1])), Math.max(...p.map((q) => q[0])), Math.max(...p.map((q) => q[1]))] : [-R / 2, -R / 2, R / 2, R / 2]; }, [commerce, R]);
  const needle = useRef<HTMLDivElement>(null), north = useRef<number | null>(null);   // compass: needle, turn start (−1 = pressed)
  const focus = useRef<Fx | null>(null), [near, setNear] = useState<Lot | null>(null);   // close look: ref for the frame loop, state for the controls / button
  const onFocus = (L: Lot) => { focus.current = { L, t: -1, out: false, back: focus.current?.back }; FOCUS.at = { x: L.x, z: L.z }; setNear(L); };   // keep the first "back"
  const leave = () => { if (focus.current) { focus.current = { ...focus.current, t: -1, out: true }; FOCUS.at = null; setNear(null); } };   // fly back
  return (<div style={{ position: 'relative', flex: 1, display: 'flex', width: '100%', height: '100%' }}>{/* fills its parent: the app's View and the admin preview's fixed box */}
    <Canvas shadows dpr={[1, 2]} gl={{ toneMapping: THREE.NoToneMapping }} camera={{ fov: r.camera.fov, near: 1, far }} style={{ flex: 1 }} onPointerMissed={() => tap('', r.camera.double_tap_ms, leave)}>{/* double tap on nothing = back (own timing, iPhone too) */}{/* Atmo tone-maps the sky and the lights itself; dpr ≤ 2 for phones */}
      {sky && <Atmo lat={sky.lat} lon={sky.lon} cover={sky.w?.cloud_cover ?? 0} nightExposure={sky.cam.night_exposure} R={R} stars={sky.stars} litPct={r.window_lit} onLoaded={() => setGo(true)} />}
      {sky?.w && <Weather w={sky.w} p={sky.wx} inM={Math.hypot(lay.w, lay.d) * r.cell_m / 2} outM={(terrainM ?? R * 4) / 2} eye={r.camera.end_dir} />}{/* no live data = no clouds / rain (never guessed) */}
      <group scale={r.cell_m}><Scene id={id} lay={lay} r={r} look={look} t={t} vacant={vacant} commerce={commerce} blds={blds} onPick={onPick} onLot={onLot} onFocus={onFocus} /></group>{/* cells -> metres */}
      <Rig lay={lay} look={look} r={r} go={go} onReady={onReady} box={box} needle={needle} north={north} focus={focus} near={near} />
    </Canvas>
    {near && <div onClick={leave} style={{ position: 'absolute', left: 12, bottom: 64, padding: '6px 14px', borderRadius: 16, background: '#ffffffdd', border: '1px solid #44556688', font: 'bold 14px sans-serif', cursor: 'pointer' }}>{tr('district_back')}</div>}{/* 返回 */}
    <div onClick={() => { north.current = -1; }} title="N"   // owner 12-05: a 3D compass; press = face north
      style={{ position: 'absolute', right: 12, bottom: 64, width: 56, height: 56, perspective: 160, cursor: 'pointer' }}>
      <div ref={needle} style={{ width: 56, height: 56, borderRadius: 28, background: '#ffffffdd', border: '2px solid #44556688', boxShadow: '0 2px 6px #0004', position: 'relative' }}>
        <div style={{ position: 'absolute', left: 22, top: 4, width: 0, height: 0, borderLeft: '6px solid transparent', borderRight: '6px solid transparent', borderBottom: '24px solid #e0312b' }} />
        <div style={{ position: 'absolute', left: 22, top: 28, width: 0, height: 0, borderLeft: '6px solid transparent', borderRight: '6px solid transparent', borderTop: '24px solid #8899aa' }} />
        <div style={{ position: 'absolute', left: 0, right: 0, top: -2, textAlign: 'center', font: 'bold 11px sans-serif', color: '#e0312b' }}>N</div>
      </div></div>
  </div>);
}
