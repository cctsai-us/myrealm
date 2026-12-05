// 商業區 3D scene (owner 12-04/05): real ground, the 商業區's grid streets + buildings from the server, center tower, street life.
import { useMemo } from 'react';                                             // build once per input
import type { Building, Heights, Layout, Rules } from './layout';
import Town from './Town'; import { town as makeTown, type Bld, type Commerce, type Lot } from './town'; import type { Style } from './cuteKit';
import CenterTower from './CenterTower'; import StreetLife from './StreetLife'; import type { Wx, WxLook } from './Weather'; import type { Star } from './Stars'; import Terrain from './Terrain';
export type Look = { floor_h: number; ground: string; street: string; center: string; highrise: string[]; shop: string[];   // district_rules.look
  forest: string; sky: string; sky_top: string; window: string; tree: string; trunk: string; lamp: string; lamp_light: string; roof: string; sea: string; styles: Style[]; cars: string[] };   // owner 12-04
export type SkyIn = { lat: number; lon: number; w: Wx | null;            // metro centre + live weather (owner 12-04)
  cam: { night_exposure: number; sky_light: number }; wx: WxLook; stars: Star[] };   // Metros camera + weather params; real stars ([] = none)
type Props = { id: string; lay: Layout; r: Rules; look: Look; t: Heights | null; vacant: string; commerce: Commerce[]; blds: Bld[]; onPick: (b: Building) => void; onLot?: (id: string) => void; onFocus?: (L: Lot) => void };   // onFocus: a building double-clicked

export default function Scene({ id, lay, r, look, t, vacant, commerce, blds, onPick, onLot, onFocus }: Props) {
  const tw = useMemo(() => makeTown(commerce, blds, r.cell_m), [commerce, blds, r]);   // the server's grid streets + buildings (owner 12-05)
  const fullM = (r as any).lod_full_m as number;                         // full cute detail inside this (Metros area.lod)
  return (<>
    <Terrain inside={tw.inside} t={t} r={r} look={look} />{/* neighbours always; hills only with heights */}
    <StreetLife id={id} town={tw} r={r} look={look} />
    <Town town={tw} r={r} look={look} fullM={fullM} vacant={vacant} onLot={onLot} onFocus={onFocus} />
    <group position={[-lay.w / 2, 0, -lay.d / 2]}>{/* the district itself, centred on the origin */}
      {lay.buildings.map((b, i) => {                                   // the grid is gone (owner 12-05): only Taipei 101 stays from it
        const h = b.floors * look.floor_h;
        if (b.kind === 'center') return <CenterTower key={`b${i}`} b={b} h={h} tiers={r.center_tiers} pct={r.tower_pct} color={look.center}
          floorH={look.floor_h} winW={r.window_w} winColor={look.window} alpha={r.window_alpha} unit={r.cell_m} onPick={onPick} />;
        return null;
      })}
    </group>
  </>);
}
