// 商業區 surroundings (owner 12-04): real ground around the center (height PNG) + the neighbour blocks, one draw call each.
import { useMemo } from 'react';                                             // build once per input
import * as THREE from 'three';                                              // geometry, instancing
import { heightAt, type Block, type Heights, type Rules } from './layout';  // shared with StreetLife
import type { Look } from './Scene';                                         // colours (district_rules.look)
import { windowMaterial } from './windowMaterial';                           // walls with windows
type Props = { blocks: Block[]; t: Heights | null; r: Rules; look: Look };   // no heights: flat, no hills

export default function Terrain({ blocks, t, r, look }: Props) {
  const ground = useMemo(() => { if (!t) return null;                      // the terrain mesh, flat under every block
    const S = t.size / r.cell_m, g = new THREE.PlaneGeometry(S, S, t.n - 1, t.n - 1).rotateX(-Math.PI / 2);   // row 0 = north
    const p = g.attributes.position, col: number[] = [], cG = new THREE.Color(look.ground), cF = new THREE.Color(look.forest), c = new THREE.Color();
    const inside = (x: number, z: number) => blocks.some((k) => x >= k.ox - 1 && x <= k.ox + k.lay.w + 1 && z >= k.oz - 1 && z <= k.oz + k.lay.d + 2);
    for (let i = 0; i < p.count; i++) { const town = inside(p.getX(i), p.getZ(i)), y = heightAt(t, r, p.getX(i), p.getZ(i));
      p.setY(i, town ? -0.05 : y);                                           // flat (just under the streets) where the town is
      c.copy(cG).lerp(cF, town ? 0 : Math.min(1, Math.max(0, (y * r.cell_m - 15) / 60))); col.push(c.r, c.g, c.b); }   // higher = forest
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.computeVertexNormals(); return g;
  }, [blocks, t, r, look]);
  const [strips, towers] = useMemo(() => {                                   // neighbour streets + buildings (the center has its own)
    const one = new THREE.Object3D(), nb = blocks.slice(1), s: [number, number, number, number, string][] = [];
    nb.forEach((k) => { s.push([k.ox, k.oz, k.lay.w, k.lay.d + 1, look.ground]);   // the block's own ground
      k.lay.streetX.forEach((x) => s.push([k.ox + x, k.oz, 1, k.lay.d + 1, look.street]));
      k.lay.streetZ.concat([k.lay.d]).forEach((z) => s.push([k.ox, k.oz + z, k.lay.w, 1, look.street])); });   // + the street to the next row
    const sm = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial(), s.length);
    s.forEach(([x, z, w, d, c], i) => { one.position.set(x + w / 2, c === look.street ? 0.01 : 0, z + d / 2); one.scale.set(w, 1, d);
      one.updateMatrix(); sm.setMatrixAt(i, one.matrix); sm.setColorAt(i, new THREE.Color(c)); });
    const all = nb.flatMap((k) => k.lay.buildings.map((b) => ({ b, k })));
    const bm = new THREE.InstancedMesh(new THREE.BoxGeometry(0.85, 1, 0.85), windowMaterial('#ffffff', look.floor_h, r.window_w, look.window), all.length);
    all.forEach(({ b, k }, i) => { const h = b.floors * look.floor_h, pal = b.kind === 'shop' ? look.shop : look.highrise;
      one.position.set(k.ox + b.x + b.size / 2, h / 2, k.oz + b.z + b.size / 2); one.scale.set(b.size, h, b.size); one.updateMatrix();
      bm.setMatrixAt(i, one.matrix); bm.setColorAt(i, new THREE.Color(pal[i % pal.length])); });
    sm.receiveShadow = bm.receiveShadow = bm.castShadow = true; return [sm, bm];
  }, [blocks, r, look]);
  return (<>
    {ground && <mesh geometry={ground} receiveShadow><meshStandardMaterial vertexColors /></mesh>}{/* hills in forest colour */}
    <mesh rotation-x={-Math.PI / 2} position-y={-0.3} receiveShadow><circleGeometry args={[4000, 64]} /><meshStandardMaterial color={look.ground} /></mesh>{/* ground to the horizon: never a void under the edge */}
    <primitive object={strips} /><primitive object={towers} />{/* every neighbour block */}
  </>);
}
