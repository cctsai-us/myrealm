// 商業區 windows (owner 12-04): one row of windows per floor, drawn by the shader from world position (no texture, any zoom).
import * as THREE from 'three';                                              // materials + colours
export const NIGHT = { glow: { value: 0 }, lit: { value: 0 }, lamps: new Set<THREE.MeshStandardMaterial>(), pools: new Set<THREE.Material>() };   // + light pools under the lamps   // city lights (owner 12-04): Atmo sets them once a minute
export function windowMaterial(color: string, floorH: number, winW: number, winColor: string, alpha: number, unit: number) {   // alpha = view.window.alpha; unit = metres per cell
  const m = new THREE.MeshStandardMaterial({ color });                       // the wall colour (instance colours also work)
  m.onBeforeCompile = (s) => {                                               // add the window grid to three's standard shader
    s.uniforms.uGlow = NIGHT.glow; s.uniforms.uLit = NIGHT.lit;         // shared: one update lights every building
    s.uniforms.FH = { value: floorH * unit }; s.uniforms.WW = { value: winW * unit };   // cells -> metres (the world is in metres) s.uniforms.WC = { value: new THREE.Color(winColor) };
    s.vertexShader = 'varying vec3 vWP; varying vec3 vWN;\n' + s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
      vec4 wp = vec4(transformed, 1.0); vec3 wn = objectNormal;              // this vertex, its normal
      #ifdef USE_INSTANCING
        wp = instanceMatrix * wp; wn = mat3(instanceMatrix) * wn;            // one of many buildings
      #endif
      vWP = (modelMatrix * wp).xyz; vWN = normalize(mat3(modelMatrix) * wn);`);   // world position + normal
    s.fragmentShader = 'uniform float uGlow; uniform float uLit; uniform float FH; uniform float WW; uniform vec3 WC; varying vec3 vWP; varying vec3 vWN;\n' +
      s.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
      float wall = 1.0 - step(0.5, abs(vWN.y));                              // side faces only, never the roof
      float fy = fract(vWP.y / FH), fx = fract((abs(vWN.x) > 0.5 ? vWP.z : vWP.x) / WW);   // place inside its floor / column
      float win = step(0.3, fy) * step(fy, 0.8) * step(0.18, fx) * step(fx, 0.82) * wall;   // the glass part
      diffuseColor.rgb = mix(diffuseColor.rgb, WC, win * ${alpha.toFixed(3)});`)          // glass colour over the wall
      .replace('#include <opaque_fragment>', `
      float fw = max(fwidth(vWP.y / FH), fwidth((abs(vWN.x) > 0.5 ? vWP.z : vWP.x) / WW));   // floors / columns per screen pixel
      float sc = exp2(ceil(log2(max(fw * 2.0, 1.0))));                   // far away: 2x2, 4x4 … windows as one cell, each cell >= 2 pixels
      vec2 cell = vec2((abs(vWN.x) > 0.5 ? vWP.z : vWP.x) / (WW * sc), vWP.y / (FH * sc));   // this cell on the wall
      vec2 f = fract(cell); float glass = step(0.3, f.y) * step(f.y, 0.8) * step(0.18, f.x) * step(f.x, 0.82) * wall;   // same glass shape as by day
      vec3 q = fract(vec3(floor(cell), floor((abs(vWN.x) > 0.5 ? vWP.x : vWP.z) / WW) + sc) * vec3(0.1031, 0.1030, 0.0973));   // which cell, which wall, which size (Hoskins hash: no sin)
      q += dot(q, q.yxz + 33.33); float wid = fract((q.x + q.y) * q.z);   // each cell's fixed number 0..1
      outgoingLight = max(outgoingLight, WC * uGlow * glass * step(wid, uLit));   // its own light; never brighter than the lamp, never added on daylight (no wash at dusk)
      #include <opaque_fragment>`); };              // at night: its own light
  return m;                                                                  // one material, shared by many buildings
}
