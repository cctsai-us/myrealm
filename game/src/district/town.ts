// 商業區 town (owner 12-05): everything comes from the server — the area's real OSM streets (GET district → commerce[].layout)
// and its buildings (GET /player/commerce/{id}/buildings). Here they only turn into scene units (cells).
export type Street = { pts: [number, number][]; w: number; kind: string };   // metres, x east / z south; OSM highway kind
export type Commerce = { id: string; layout: { streets: Street[]; boundary: [number, number][] } };
export type Sign = { text: Record<string, string>; bg: string; fg: string } | null;
export type Bld = { id: string; commerce: string; x: number; z: number; rot_deg: number; w_m: number; d_m: number; floors: number; style: number; sign: Sign; leasing: boolean; model: string | null };
export type Road = { pts: [number, number][]; w: number };   // cells
export type Lot = { id: string; x: number; z: number; w: number; d: number; rot: number; floors: number; style: number; sign: Sign; leasing: boolean; model: string | null };   // model: glb asset id   // rot = rotation.y
export type Town = { roads: Road[]; lots: Lot[]; inside: (x: number, z: number) => boolean };

export function town(areas: Commerce[], blds: Bld[], cell_m: number): Town {
  const k = 1 / cell_m;                                                // metres -> cells
  const roads = areas.flatMap((c) => c.layout.streets.map((s) => ({ pts: s.pts.map(([x, z]) => [x * k, z * k] as [number, number]), w: s.w * k })));
  const polys = areas.map((c) => c.layout.boundary.map(([x, z]) => [x * k, z * k]));
  const inside = (x: number, z: number) => polys.some((p) => { let hit = false;   // ray casting, like the server
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > z) !== (p[j][1] > z) && x < p[i][0] + (z - p[i][1]) * (p[j][0] - p[i][0]) / (p[j][1] - p[i][1])) hit = !hit;
    return hit; });
  const lots = blds.map((b) => ({ id: b.id, x: b.x * k, z: b.z * k, w: b.w_m * k, d: b.d_m * k, rot: Math.PI - b.rot_deg * Math.PI / 180,   // rot_deg 0 = faces north (−z)
    floors: b.floors, style: b.style, sign: b.sign, leasing: b.leasing, model: b.model }));
  return { roads, lots, inside };
}
