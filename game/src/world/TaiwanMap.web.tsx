// 世界地圖 (owner 12-04): the country's 2.5D picture; drag, wheel / pinch zoom; tap a landmark -> dive in -> its 商業區.
import { useEffect, useRef, useState } from 'react';                   // state, handles
import { lang } from '../i18n';                                         // which name to show
export type Point = { landmark: string; x: number; y: number; name: Record<string, string> | null; district: string | null };
export type Props = { image: string; sea: string; points: Point[]; onEnter: (district: string) => void };

export default function TaiwanMap({ image, sea, points, onEnter }: Props) {
  const box = useRef<HTMLDivElement>(null), img = useRef<HTMLImageElement>(null), ptrs = useRef(new Map<number, [number, number]>());
  const [v, setV] = useState({ k: 0, x: 0, y: 0, w: 0, h: 0 });           // zoom, offset, picture size (0 = not loaded)
  const fit = (w: number, h: number) => Math.min(innerWidth / w, (box.current?.clientHeight ?? innerHeight) / h);   // whole map on screen
  const home = (w: number, h: number) => { const k = fit(w, h); setV({ k, w, h, x: (innerWidth - w * k) / 2, y: ((box.current?.clientHeight ?? innerHeight) - h * k) / 2 }); };
  const zoomAt = (s: typeof v, nk: number, cx: number, cy: number) => { nk = Math.max(fit(s.w, s.h), Math.min(fit(s.w, s.h) * 10, nk));
    return { ...s, k: nk, x: cx - (cx - s.x) * nk / s.k, y: cy - (cy - s.y) * nk / s.k }; };   // keep the point under the finger
  useEffect(() => { const i = img.current; if (i) i.onload = () => home(i.naturalWidth, i.naturalHeight); }, [image]);
  const dive = (p: Point) => { if (!p.district) return; const s = v, t0 = performance.now(), k1 = fit(s.w, s.h) * 5;   // 5x, then the 3D
    const cx = innerWidth / 2, cy = (box.current?.clientHeight ?? innerHeight) / 2, x1 = cx - p.x * s.w * k1, y1 = cy - p.y * s.h * k1;
    const step = (now: number) => { const a = Math.min(1, (now - t0) / 1300), e = a * a * (3 - 2 * a);
      setV({ ...s, k: s.k + (k1 - s.k) * e, x: s.x + (x1 - s.x) * e, y: s.y + (y1 - s.y) * e });
      a < 1 ? requestAnimationFrame(step) : onEnter(p.district!); };
    requestAnimationFrame(step); };
  const down = (e: React.PointerEvent) => { (e.target as Element).setPointerCapture?.(e.pointerId); ptrs.current.set(e.pointerId, [e.clientX, e.clientY]); };
  const move = (e: React.PointerEvent) => { const m = ptrs.current, old = m.get(e.pointerId); if (!old) return;
    const before = [...m.values()]; m.set(e.pointerId, [e.clientX, e.clientY]); const now = [...m.values()];
    if (now.length === 1) setV((s) => ({ ...s, x: s.x + e.clientX - old[0], y: s.y + e.clientY - old[1] }));   // drag
    else { const d = (q: number[][]) => Math.hypot(q[0][0] - q[1][0], q[0][1] - q[1][1]);   // pinch
      setV((s) => zoomAt(s, s.k * d(now) / d(before), (now[0][0] + now[1][0]) / 2, (now[0][1] + now[1][1]) / 2)); } };
  const up = (e: React.PointerEvent) => ptrs.current.delete(e.pointerId);
  return (
    <div ref={box} style={{ flex: 1, position: 'relative', overflow: 'hidden', background: sea, touchAction: 'none' }}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onWheel={(e) => { const r = box.current!.getBoundingClientRect(); setV((s) => zoomAt(s, s.k * Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top)); }}>
      <img ref={img} src={image} draggable={false} alt="" style={{ position: 'absolute', left: 0, top: 0, transformOrigin: '0 0',
        transform: `translate(${v.x}px,${v.y}px) scale(${v.k || 0.0001})`, userSelect: 'none' }} />
      {v.k > 0 && points.filter((p) => p.district).map((p) => (
        <div key={p.landmark} onPointerDown={(e) => e.stopPropagation()} onClick={() => dive(p)}
          style={{ position: 'absolute', left: v.x + p.x * v.w * v.k, top: v.y + p.y * v.h * v.k, transform: 'translate(-50%,-100%)',
                   display: 'flex', flexDirection: 'column', alignItems: 'center', cursor: 'pointer' }}>
          <b style={{ background: '#c0392b', color: '#fff', fontSize: 13, padding: '3px 9px', borderRadius: 7 }}>{p.name?.[lang()] || p.name?.zh_tw}</b>
          <i style={{ width: 10, height: 10, borderRadius: 5, background: '#c0392b', border: '2px solid #fff', marginTop: 3 }} /></div>))}
    </div>);
}
