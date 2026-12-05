// 商業區 layout (owner 12-04): streets + buildings from setting district_rules; same id = same layout (seeded).
export type Rules = { ew_streets: number; ns_streets: number; buildings_min: number; buildings_max: number;   // owner: 2 / 4 / 30 / 50
  block_w: number; block_d: number; highrise_share: number; highrise_floors: [number, number]; shop_floors: [number, number];   // owner gives
  cell_m: number; rings: number; flat_max_m: number; traffic_rings: number; tree_every: number; lamp_every: number;
  cars_per_street: number; car_speed: number; clouds: number; window_w: number; fog?: [number, number]; center_tiers: number;   // owner 12-04
  camera: Cam; tower_pct: number[]; window_alpha: number; window_lit: [number, number] };   // Metros params (4b, owner 12-04)
export type Cam = { fov: number; fly_s: number; start_x: number; end_dir: [number, number, number]; margin: number; min_x: number; max_x: number; polar_max_deg: number; night_exposure: number; eye_m: number; focus_s: number; double_tap_ms: number };   // view.camera; eye_m / focus_s: double-click close look
export type Building = { x: number; z: number; size: 1 | 2; floors: number; kind: 'center' | 'highrise' | 'shop' };
export type Layout = { w: number; d: number; streetX: number[]; streetZ: number[]; buildings: Building[] };

export function rng(seed: string) {                                                  // small seeded random (mulberry32)
  let a = [...seed].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7);      // the district id -> a number
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };   // 0..1
}

export function layout(id: string, r: Rules): Layout {
  const rnd = rng(id);                                                        // same district, same town
  const streetX = Array.from({ length: r.ns_streets }, (_, i) => i * (r.block_w + 1));   // N-S streets, edges included
  const streetZ = Array.from({ length: r.ew_streets }, (_, j) => (j + 1) * (r.block_d + 1) - 1);   // E-W streets, inside
  const w = streetX[streetX.length - 1] + 1, d = (r.ew_streets + 1) * r.block_d + r.ew_streets;   // grid size in cells
  const used = new Set<string>();                                             // taken cells "x,z"
  const free = (x: number, z: number, s: number) => {                         // a lot of s x s fits here
    for (let i = 0; i < s; i++) for (let k = 0; k < s; k++) {
      const cx = x + i, cz = z + k;
      if (cx >= w || cz >= d || streetX.includes(cx) || streetZ.includes(cz) || used.has(`${cx},${cz}`)) return false; }
    return true; };
  const take = (x: number, z: number, s: number) => { for (let i = 0; i < s; i++) for (let k = 0; k < s; k++) used.add(`${x + i},${z + k}`); };
  const pick = (s: number) => {                                               // a random free lot of size s
    const c: [number, number][] = [];
    for (let x = 0; x < w; x++) for (let z = 0; z < d; z++) if (free(x, z, s)) c.push([x, z]);
    return c.length ? c[Math.floor(rnd() * c.length)] : null; };
  const floors = ([a, b]: [number, number]) => a + Math.floor(rnd() * (b - a + 1));   // inside the owner's range
  const out: Building[] = [];
  const cx = Math.floor(w / 2) - 1, cz = Math.floor(d / 2) - 1;               // the center lot (Taipei 101)
  if (free(cx, cz, 2)) { take(cx, cz, 2); out.push({ x: cx, z: cz, size: 2, floors: r.highrise_floors[1] * 2, kind: 'center' }); }
  const n = r.buildings_min + Math.floor(rnd() * (r.buildings_max - r.buildings_min + 1));   // 30..50
  const high = Math.round(n * r.highrise_share);                              // how many towers
  for (let i = out.length; i < n; i++) {
    const s = i <= high ? 2 : 1, p = pick(s);                                 // towers first (they need 2 x 2)
    if (!p) break;                                                            // the blocks are full
    take(p[0], p[1], s); out.push({ x: p[0], z: p[1], size: s, floors: floors(s === 2 ? r.highrise_floors : r.shop_floors), kind: s === 2 ? 'highrise' : 'shop' });
  }
  return { w, d, streetX, streetZ, buildings: out };
}

export type Block = { dx: number; dz: number; ox: number; oz: number; lay: Layout };   // one town block, ox/oz = its corner
export type Heights = { n: number; size: number; h: Uint16Array };                    // metres, north -> south, west -> east

export function heightAt(t: Heights, r: Rules, x: number, z: number) {      // cells above 101's own ground, bilinear
  const S = t.size / r.cell_m, f = (v: number) => (v / S + 0.5) * (t.n - 1);  // terrain size in cells; cell -> grid point
  const fx = f(x), fz = f(z), i = Math.max(0, Math.min(t.n - 2, Math.floor(fx))), j = Math.max(0, Math.min(t.n - 2, Math.floor(fz)));
  const a = fx - i, b = fz - j, c = (t.n - 1) / 2, h0 = t.h[c * t.n + c];    // weights; the center point = 0
  const H = (q: number, s: number) => (t.h[s * t.n + q] - h0) / r.cell_m;    // metres -> cells
  return H(i, j) * (1 - a) * (1 - b) + H(i + 1, j) * a * (1 - b) + H(i, j + 1) * (1 - a) * b + H(i + 1, j + 1) * a * b;
}

export function cityBlocks(id: string, r: Rules, center: Layout, t: Heights | null): Block[] {
  const PW = center.w - 1, PD = center.d + 1;                               // pitch: edge N-S streets shared; one E-W street between rows
  const out: Block[] = [{ dx: 0, dz: 0, ox: -center.w / 2, oz: -center.d / 2, lay: center }];   // the district itself
  for (let dz = -r.rings; dz <= r.rings; dz++) for (let dx = -r.rings; dx <= r.rings; dx++) {
    if (!dx && !dz) continue;                                                // already in
    const ox = dx * PW - center.w / 2, oz = dz * PD - center.d / 2;          // its corner
    if (t) { let s = 0, k = 0;                                               // average height over the block
      for (let x = ox; x <= ox + center.w; x += 2) for (let z = oz; z <= oz + PD; z += 2) { s += Math.abs(heightAt(t, r, x, z)); k++; }
      if (s / k * r.cell_m > r.flat_max_m) continue; }                       // on a hill: leave it green
    const L = layout(`${id}:${dx},${dz}`, r);                                // same rules, its own seed
    out.push({ dx, dz, ox, oz, lay: { ...L, buildings: L.buildings.filter((b) => b.kind !== 'center') } });   // one center only
  }
  return out;
}
