// The real moon (owner 12-04): place from moon.ts, real size 0.52°, lit by the real sun direction (the phase comes out by
// itself); brightness from MOON_LX through the sky's exposure; moonlight on the town, cut by clouds. No shadows (phones).
import { useFrame, useThree } from '@react-three/fiber';               // per frame; camera
import { useMemo, useRef, useState } from 'react';                      // once; handles; light state
import * as THREE from 'three';                                         // sphere, light
import { MOON_LX, SUN_LX } from './light';                              // full-moon and sun illuminance (lux)
import { moon } from './moon';                                          // the moon's real place + lit fraction
import { sunAt } from './skyShader';                                    // how much light gets through the air at that height
type V = [number, number, number];
const HALF = 0.26 * Math.PI / 180, OMEGA = Math.PI * HALF * HALF;       // the moon's angular radius; its solid angle (sr)

export default function Moon({ lat, lon, ex, sun, sunUnit, k, R }: { lat: number; lon: number; ex: number; sun: V; sunUnit: number; k: number; R: number }) {
  const { camera } = useThree(), disc = useRef<THREE.Mesh>(null), lamp = useRef<THREE.DirectionalLight>(null), last = useRef(-1);
  const [dir, setDir] = useState<V>([0, -1, 0]), [lit, setLit] = useState(0);
  const mat = useMemo(() => new THREE.ShaderMaterial({ uniforms: { uSun: { value: new THREE.Vector3() }, uL: { value: 0 } }, depthWrite: false,
    vertexShader: 'varying vec3 vN; void main(){ vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position, 1.0); }',
    fragmentShader: 'uniform vec3 uSun; uniform float uL; varying vec3 vN; void main(){ float v = 1.0 - exp(-uL * max(dot(vN, uSun), 0.0)); gl_FragColor = vec4(vec3(v), 1.0); }' }), []);   // lit side faces the sun
  useFrame(() => { if (!disc.current || !lamp.current) return;
    const far = (camera as THREE.PerspectiveCamera).far * 0.85;          // in front of the stars, inside the far plane
    disc.current.position.set(camera.position.x + dir[0] * far, camera.position.y + dir[1] * far, camera.position.z + dir[2] * far);
    disc.current.scale.setScalar(far * Math.tan(HALF));                 // real size on screen
    const min = Math.floor(Date.now() / 60000); if (min === last.current) return; last.current = min;   // once a minute
    const m = moon(lat, lon, new Date()), d: V = [Math.sin(m.az) * Math.cos(m.alt), Math.sin(m.alt), -Math.cos(m.az) * Math.cos(m.alt)];   // x east, y up, -z north
    setDir(d); setLit(m.lit); });
  const T = sunAt(dir), E = MOON_LX * lit / SUN_LX * sunUnit * k;        // air in the way; moonlight in sky units (lit share of a full moon)
  mat.uniforms.uSun.value.set(...sun); mat.uniforms.uL.value = MOON_LX / SUN_LX * sunUnit / OMEGA * k * ex * (T[1] / Math.max(sunUnit, 1e-9));   // the disc's brightness per pixel
  const tone = new THREE.Color(...(T.map((x) => 1 - Math.exp(-x / Math.max(sunUnit, 1e-9) * E * ex)) as V));   // moonlight colour, same tone curve
  if (lamp.current) lamp.current.position.set(dir[0] * R * 3, dir[1] * R * 3, dir[2] * R * 3);
  return <><mesh ref={disc} material={mat} renderOrder={-1} frustumCulled={false}><sphereGeometry args={[1, 24, 16]} /></mesh>
    <directionalLight ref={lamp} color={tone} intensity={Math.PI * Math.max(0, dir[1])} /></>;   // like the sun: π · height
}
