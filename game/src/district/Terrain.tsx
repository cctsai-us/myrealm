// 商業區 surroundings (owner 12-04): real ground around the center (height PNG) + the neighbour blocks, one draw call each.
import { useMemo } from 'react';
import { NIGHT } from './windowMaterial';                                  // how dark it is now                                             // build once per input
import * as THREE from 'three';                                              // geometry, instancing
import { heightAt, type Heights, type Rules } from './layout';                // shared with StreetLife
import type { Look } from './Scene';                                         // colours (district_rules.look)
type Props = { inside: (x: number, z: number) => boolean; t: Heights | null; r: Rules; look: Look };   // inside: the 商業區 (flat)   // no heights: flat, no hills

export default function Terrain({ inside, t, r, look }: Props) {
  const ground = useMemo(() => { if (!t) return null;                      // the terrain mesh, flat under every block
    const S = t.size / r.cell_m, g = new THREE.PlaneGeometry(S, S, t.n - 1, t.n - 1).rotateX(-Math.PI / 2);   // row 0 = north
    const p = g.attributes.position, col: number[] = [], town_: number[] = [], cG = new THREE.Color(look.ground), cF = new THREE.Color(look.forest), cS = new THREE.Color(look.sea), c = new THREE.Color();   // + the sea (owner 12-05)
    const sea = new Uint8Array(t.n * t.n), q: number[] = [];               // sea = 0 m joined to the map's edge (owner 12-05: 0 m inside the land stays land)
    for (let i = 0; i < t.n; i++) for (const k of [i, (t.n - 1) * t.n + i, i * t.n, i * t.n + t.n - 1]) if (t.h[k] === 0 && !sea[k]) { sea[k] = 1; q.push(k); }   // edge cells at 0 m
    while (q.length) { const k = q.pop()!, x = k % t.n, z = (k - x) / t.n;   // spread through neighbouring 0 m cells
      for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const X = x + dx, Z = z + dz, j = Z * t.n + X;
        if (X >= 0 && Z >= 0 && X < t.n && Z < t.n && !sea[j] && t.h[j] === 0) { sea[j] = 1; q.push(j); } } }
    for (let i = 0; i < p.count; i++) { const town = inside(p.getX(i), p.getZ(i)), y = heightAt(t, r, p.getX(i), p.getZ(i));
      p.setY(i, town ? -0.05 : y);                                           // flat (just under the streets) where the town is
      c.copy(cG).lerp(cF, town ? 0 : Math.min(1, Math.max(0, (y * r.cell_m - 15) / 60)));   // higher = forest
      if (!town && sea[i]) c.copy(cS);                                       // vertex i = grid point i (row 0 north, west -> east)
      col.push(c.r, c.g, c.b); town_.push(town ? 1 : 0); }
    g.setAttribute('town', new THREE.Float32BufferAttribute(town_, 1));   // 1 = inside the 商業區 (stays lit at night)
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.computeVertexNormals(); return g;
  }, [inside, t, r, look]);
  const [mHill, mFar] = useMemo(() => [nightDark(new THREE.MeshStandardMaterial({ vertexColors: true }), true, r.camera.night_exposure),
    nightDark(new THREE.MeshStandardMaterial({ color: look.ground }), false, r.camera.night_exposure)], [r, look]);   // owner 12-05: land outside the area goes dark at night
  return (<>
    {ground && <mesh geometry={ground} material={mHill} receiveShadow />}{/* hills in forest colour */}
    <mesh rotation-x={-Math.PI / 2} position-y={-0.3} receiveShadow><circleGeometry args={[4000, 64]} /><primitive object={mFar} attach="material" /></mesh>{/* ground to the horizon: never a void under the edge */}
  </>);
}

function nightDark(m: THREE.MeshStandardMaterial, perVertex: boolean, dark: number) {   // at night, outside the 商業區: × Metros camera.night_exposure
  m.onBeforeCompile = (s) => { s.uniforms.uGlow = NIGHT.glow; s.uniforms.uDark = { value: dark };   // NIGHT.glow: 0 by day, 1 after dusk (Atmo)
    s.vertexShader = (perVertex ? 'attribute float town;\n' : '') + 'varying float vTown;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      vTown = ${perVertex ? 'town' : '0.0'};`);                                 // the land's own flag; the far ground is never the area
    s.fragmentShader = 'uniform float uGlow; uniform float uDark; varying float vTown;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `
      outgoingLight *= mix(1.0, uDark, uGlow * (1.0 - vTown));               // dark outside, as lit as by day inside
      #include <opaque_fragment>`); };
  return m; }
