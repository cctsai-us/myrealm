// Metros params -> what the 3D code reads (owner 12-04): one place maps templates/estates/metro_view.json onto the
// scene's rules / look, so every component reads the Metros page, never district_rules or a number in code.
import type { Rules } from './layout';                                // the layout's rules
import type { Look } from './Scene';                                  // the scene's colours
export type View = any;                                               // templates/estates/metro_view.json (one row)

export function fromView(v: View, old: Rules): { r: Rules; look: Look } {   // old = district_rules: rings + fog until lod (owner 12-04 "4a a")
  const r = { ...v.blocks, ...v.street,                               // block + street numbers as they are
    rings: old.rings,                                                 // kept from district_rules until lod (4d)
    window_w: v.window.w, center_tiers: v.tower.tiers,                // window width, tower sections
    camera: v.camera, tower_pct: v.tower.parts_pct, window_alpha: v.window.alpha, window_lit: v.window.lit_pct,
    lod_full_m: Math.max(0, ...v.area.lod.filter((l: any) => l.detail === 'full').map((l: any) => l.to_m)) } as Rules;   // 4b: Canvas / CenterTower / windows
  return { r, look: { ...v.look } as Look };                          // colours as typed on the Metros page
}
