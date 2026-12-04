// 商業區 windows (owner 12-04): one row of windows per floor, drawn by the shader from world position (no texture, any zoom).
import * as THREE from 'three';                                              // materials + colours
export function windowMaterial(color: string, floorH: number, winW: number, winColor: string) {
  const m = new THREE.MeshStandardMaterial({ color });                       // the wall colour (instance colours also work)
  m.onBeforeCompile = (s) => {                                               // add the window grid to three's standard shader
    s.uniforms.FH = { value: floorH }; s.uniforms.WW = { value: winW }; s.uniforms.WC = { value: new THREE.Color(winColor) };
    s.vertexShader = 'varying vec3 vWP; varying vec3 vWN;\n' + s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
      vec4 wp = vec4(transformed, 1.0); vec3 wn = objectNormal;              // this vertex, its normal
      #ifdef USE_INSTANCING
        wp = instanceMatrix * wp; wn = mat3(instanceMatrix) * wn;            // one of many buildings
      #endif
      vWP = (modelMatrix * wp).xyz; vWN = normalize(mat3(modelMatrix) * wn);`);   // world position + normal
    s.fragmentShader = 'uniform float FH; uniform float WW; uniform vec3 WC; varying vec3 vWP; varying vec3 vWN;\n' +
      s.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
      float wall = 1.0 - step(0.5, abs(vWN.y));                              // side faces only, never the roof
      float fy = fract(vWP.y / FH), fx = fract((abs(vWN.x) > 0.5 ? vWP.z : vWP.x) / WW);   // place inside its floor / column
      float win = step(0.3, fy) * step(fy, 0.8) * step(0.18, fx) * step(fx, 0.82) * wall;   // the glass part
      diffuseColor.rgb = mix(diffuseColor.rgb, WC, win * 0.75);`); };         // glass colour over the wall
  return m;                                                                  // one material, shared by many buildings
}
