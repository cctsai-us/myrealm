'use client';                                                        // runs in the browser (zoom, drag, hover)
// 我的莊園 › 都市管理 › 世界地圖 (owner 12-02): Natural Earth countries (world-atlas, bundled; no outside server) drawn
// with d3-geo in Mercator (a rectangle, so copies join with no gap); dragging left/right never ends, like spinning the
// earth; +/− buttons and the wheel zoom; one pin per landmark with a pin (precise Wikidata lat/lon).
import { useEffect, useMemo, useRef, useState } from 'react';        // projection once, focus, drag state, zoom state
import { geoMercator, geoPath } from 'd3-geo';                      // projection + SVG paths
import { feature } from 'topojson-client';                           // TopoJSON -> GeoJSON
import type { Feature, FeatureCollection, Geometry } from 'geojson'; // types only
import type { Topology, GeometryCollection } from 'topojson-specification';
import world from 'world-atlas/countries-50m.json';                  // country shapes, 1:50m (public domain Natural Earth)

export type Pin = { id: string; lat: number; lon: number; label: string; sub: string };   // one landmark on the map
export type Focus = { lat: number; lon: number; n: number } | null;  // where to centre; n changes on every click
const W = 1000, H = 520;                                             // the view box (the SVG scales to its box)
const WW = W, HH = W;                                                // one world: Mercator to ±85° is a square, WW wide
const K_MIN = 1, K_MAX = 64;                                         // zoom limits (64x: a city fills the view)
const wrap = (x: number, w: number) => ((x % w) + w) % w - w;        // offset kept inside one world width: never ends
const clampY = (y: number, k: number) => Math.min(0, Math.max(H - HH * k, y));   // never show space above/below the world

export default function WorldMap({ pins, focus, zoomIn, zoomOut }: { pins: Pin[]; focus: Focus; zoomIn: string; zoomOut: string }) {
  const { proj, shapes } = useMemo(() => {                           // once: projection + every country path
    const topo = world as unknown as Topology<{ countries: GeometryCollection }>;
    const fc = feature(topo, topo.objects.countries) as unknown as FeatureCollection<Geometry>;   // ~240 countries
    const proj = geoMercator().scale(WW / (2 * Math.PI)).translate([WW / 2, HH / 2]);   // the world = a WW x HH square
    const path = geoPath(proj);
    return { proj, shapes: fc.features.map((f: Feature<Geometry>, i) => ({ k: `${i}`, d: path(f) ?? '' })) };   // key by position: some Natural Earth ids repeat
  }, []);
  const [z, setZ] = useState({ k: 1, x: -WW, y: -(HH - H) / 2 });   // zoom: scale + offset; starts with the equator in the middle
  const drag = useRef<{ px: number; py: number; x: number; y: number } | null>(null);   // pointer start while dragging
  const svg = useRef<SVGSVGElement>(null);
  const at = (lon: number, lat: number) => proj([lon, lat]) ?? [0, 0];   // lon/lat -> world units (exact projection)

  const zoomAt = (f: number, cx = W / 2, cy = H / 2) => setZ((o) => {   // zoom by f around (cx, cy) in view units
    const k = Math.min(K_MAX, Math.max(K_MIN, o.k * f));             // within limits
    return { k, x: wrap(cx - (cx - o.x) * (k / o.k), WW * k), y: clampY(cy - (cy - o.y) * (k / o.k), k) };   // keep (cx, cy) still
  });
  const toUnits = (e: { clientX: number; clientY: number }) => {     // screen px -> view units
    const r = svg.current!.getBoundingClientRect();
    return { ux: ((e.clientX - r.left) / r.width) * W, uy: ((e.clientY - r.top) / r.height) * H };
  };

  useEffect(() => {                                                  // a click on a city: centre it at 16x
    if (!focus) return;
    const [px, py] = at(focus.lon, focus.lat), k = 16;
    setZ({ k, x: wrap(W / 2 - px * k, WW * k), y: clampY(H / 2 - py * k, k) });
  }, [focus]);                                                       // eslint-disable-line react-hooks/exhaustive-deps

  const r = 5 / z.k;                                                 // pin size: the same on screen at every zoom
  const world1 = (                                                   // one copy of the world: countries + pins
    <>
      <rect width={WW} height={HH} fill="#e0f2fe" />                {/* the sea */}
      {shapes.map((s) => <path key={s.k} d={s.d} fill="#f8fafc" stroke="#94a3b8" strokeWidth={0.4 / z.k} />)}   {/* countries; lines stay thin when zoomed */}
      {pins.map((p) => { const [x, y] = at(p.lon, p.lat); return (
        <g key={p.id} transform={`translate(${x},${y})`}>
          <title>{`${p.label} — ${p.sub}`}</title>                    {/* hover: landmark — city, country */}
          <path d={`M0,0 L${-r * 0.8},${-r * 1.6} A${r},${r} 0 1 1 ${r * 0.8},${-r * 1.6} Z`} fill="#ea580c" stroke="#fff" strokeWidth={1 / z.k} />   {/* tip on the exact point */}
          <circle cy={-r * 2.2} r={r * 0.4} fill="#fff" />
        </g>); })}
    </>
  );

  return (
    <div className="relative overflow-hidden rounded border bg-sky-50">
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="block w-full cursor-grab touch-none select-none active:cursor-grabbing"
        onWheel={(e) => { const { ux, uy } = toUnits(e); zoomAt(e.deltaY < 0 ? 1.25 : 0.8, ux, uy); }}   // wheel: zoom at the cursor
        onPointerDown={(e) => { (e.target as Element).setPointerCapture?.(e.pointerId); const { ux, uy } = toUnits(e); drag.current = { px: ux, py: uy, x: z.x, y: z.y }; }}
        onPointerMove={(e) => { if (!drag.current) return; const { ux, uy } = toUnits(e); const d = drag.current;
          setZ((o) => ({ ...o, x: wrap(d.x + ux - d.px, WW * o.k), y: clampY(d.y + uy - d.py, o.k) })); }}   // drag: spin left/right, pan up/down
        onPointerUp={() => { drag.current = null; }}>
        <g transform={`translate(${z.x},${z.y}) scale(${z.k})`}>
          {[-1, 0, 1, 2].map((n) => <g key={n} transform={`translate(${n * WW},0)`}>{world1}</g>)}   {/* copies side by side: no edge */}
        </g>
      </svg>
      <div className="absolute left-2 top-2 flex flex-col overflow-hidden rounded border bg-white text-lg shadow">   {/* +/− */}
        <button aria-label={zoomIn} className="px-2.5 py-0.5 hover:bg-slate-100" onClick={() => zoomAt(2)}>+</button>
        <button aria-label={zoomOut} className="border-t px-2.5 py-0.5 hover:bg-slate-100" onClick={() => zoomAt(0.5)}>−</button>
      </div>
      <div className="absolute bottom-1 right-2 text-[10px] text-slate-400">Natural Earth</div>   {/* data source */}
    </div>
  );
}
