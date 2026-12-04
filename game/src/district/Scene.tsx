// 商業區 3D scene (owner 12-04): sky, real ground + neighbour blocks, the district, center tower, street life.
import { useMemo } from 'react';                                             // build once per input
import type { Building, Heights, Layout, Rules } from './layout';
import { cityBlocks } from './layout';                                       // the district + its neighbours
import { windowMaterial } from './windowMaterial';                           // walls with windows
import CenterTower from './CenterTower'; import Lights from './Lights'; import Sky from './Sky'; import StreetLife from './StreetLife'; import Terrain from './Terrain';
export type Look = { floor_h: number; ground: string; street: string; center: string; highrise: string[]; shop: string[];   // district_rules.look
  forest: string; sky: string; sky_top: string; window: string; tree: string; trunk: string; lamp: string; roof: string; cars: string[] };   // owner 12-04
export type SkyIn = { lat: number; lon: number; w: { visibility: number; utc_offset_s: number; cloud_cover: number } | null;   // metro centre + live weather (owner 12-04)
  cam: { night_exposure: number; sky_light: number } };   // Metros camera params
type Props = { id: string; lay: Layout; r: Rules; look: Look; t: Heights | null; sky: SkyIn | null; far: number; onPick: (b: Building) => void };

export default function Scene({ id, lay, r, look, t, sky, far, onPick }: Props) {
  const blocks = useMemo(() => cityBlocks(id, r, lay, t), [id, r, lay, t]);   // the district first, then the neighbours
  const mats = useMemo(() => new Map([...look.highrise, ...look.shop].map((c) => [c, windowMaterial(c, look.floor_h, r.window_w, look.window)])), [look, r]);   // one per colour
  const flat = (key: string, x: number, z: number, w: number, d: number, color: string, y: number) => (   // one flat piece on the ground
    <mesh key={key} rotation-x={-Math.PI / 2} position={[x, y, z]} receiveShadow>
      <planeGeometry args={[w, d]} /><meshStandardMaterial color={color} />
    </mesh>);
  return (<>
    {sky && <><Sky {...sky} far={far} /><Lights {...sky} R={Math.max(lay.w, lay.d)} /></>}{/* real sky + its light; none until the metro has params */}
    <Terrain blocks={blocks} t={t} r={r} look={look} />{/* neighbours always; hills only with heights */}
    <StreetLife id={id} blocks={blocks} r={r} look={look} />
    <group position={[-lay.w / 2, 0, -lay.d / 2]}>{/* the district itself, centred on the origin */}
      {flat('ground', lay.w / 2, lay.d / 2, lay.w, lay.d, look.ground, 0)}
      {lay.streetX.map((x) => flat(`x${x}`, x + 0.5, lay.d / 2, 1, lay.d, look.street, 0.01))}{/* north-south streets */}
      {lay.streetZ.map((z) => flat(`z${z}`, lay.w / 2, z + 0.5, lay.w, 1, look.street, 0.01))}{/* east-west streets */}
      {lay.buildings.map((b, i) => {
        const h = b.floors * look.floor_h, pal = b.kind === 'shop' ? look.shop : look.highrise;   // height from its floors
        if (b.kind === 'center') return <CenterTower key={`b${i}`} b={b} h={h} tiers={r.center_tiers} color={look.center}
          floorH={look.floor_h} winW={r.window_w} winColor={look.window} onPick={onPick} />;
        return (
          <mesh key={`b${i}`} position={[b.x + b.size / 2, h / 2, b.z + b.size / 2]} material={mats.get(pal[i % pal.length])}
                castShadow receiveShadow onClick={(e) => { e.stopPropagation(); onPick(b); }}>
            <boxGeometry args={[b.size * 0.85, h, b.size * 0.85]} />
          </mesh>);
      })}
    </group>
  </>);
}
