'use client';
// 草圖板: one screen drawn 9:16 with its preset boxes (layout, % of the screen). A box of an asset slot shows the picked
// picture; click it to pick from the 素材庫 (game: the screen's own asset_id; theme: the chosen theme's file; era: set on
// the era page). Boxes can be moved (drag) and resized (bottom-right corner); the layout is saved with the screen.
import { useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import MediaBrowser, { MediaItem } from '@/components/MediaBrowser';

export type Box = { id: string; x: number; y: number; w: number; h: number; z: number };
type Slot = { slot: string; name: { zh_tw: string }; scope: string; asset_id: string };
type Props = { screen: string; layout: Box[]; slots: Slot[]; labels: Record<string, string>;
               themeAssets: Record<string, string>; eraAssets: Record<string, string>; onLayout: (b: Box[]) => void;
               onPick: (slot: Slot, assetId: string) => void };

export default function Sketchboard({ screen, layout, slots, labels, themeAssets, eraAssets, onLayout, onPick }: Props) {
  const t = useTranslations('screens');
  const ref = useRef<HTMLDivElement>(null);                          // the 9:16 frame
  const [pick, setPick] = useState<Slot | null>(null);               // the slot being picked
  const drag = useRef<{ i: number; mode: 'move' | 'size'; x0: number; y0: number; b: Box } | null>(null);

  const assetOf = (s?: Slot) => (!s ? '' : s.scope === 'game' ? s.asset_id : s.scope === 'theme' ? themeAssets[`${screen}.${s.slot}`] || ''
    : eraAssets[`${screen}.${s.slot}`] || '');                       // era: the chosen era's era.json screens
  const down = (e: React.PointerEvent, i: number, mode: 'move' | 'size') => {
    e.stopPropagation(); (e.target as HTMLElement).setPointerCapture(e.pointerId);
    drag.current = { i, mode, x0: e.clientX, y0: e.clientY, b: { ...layout[i] } };
  };
  const move = (e: React.PointerEvent) => {
    const d = drag.current, r = ref.current?.getBoundingClientRect();
    if (!d || !r) return;
    const dx = ((e.clientX - d.x0) / r.width) * 100, dy = ((e.clientY - d.y0) / r.height) * 100;   // in % of the frame
    const b = d.mode === 'move' ? { ...d.b, x: +(d.b.x + dx).toFixed(1), y: +(d.b.y + dy).toFixed(1) }
                                : { ...d.b, w: +Math.max(3, d.b.w + dx).toFixed(1), h: +Math.max(2, d.b.h + dy).toFixed(1) };
    onLayout(layout.map((x, j) => (j === d.i ? b : x)));
  };
  const up = (e: React.PointerEvent) => {
    const d = drag.current; drag.current = null;
    if (d && d.mode === 'move' && Math.abs(e.clientX - d.x0) < 3 && Math.abs(e.clientY - d.y0) < 3) {   // a click, not a drag
      const s = slots.find((x) => x.slot === layout[d.i].id);
      if (s) setPick(s);
    }
  };

  return (
    <div className="flex gap-4">
      <div ref={ref} className="relative aspect-[9/16] w-[360px] shrink-0 overflow-hidden rounded-2xl border-4 border-slate-800 bg-slate-100"
           onPointerMove={move} onPointerUp={up}>
        {[...layout].map((b, i) => ({ b, i })).sort((p, q) => p.b.z - q.b.z).map(({ b, i }) => {
          const s = slots.find((x) => x.slot === b.id), aid = assetOf(s);
          return (
            <div key={b.id + i} onPointerDown={(e) => down(e, i, 'move')}
                 className={`absolute cursor-move select-none ${s ? 'border-2 border-dashed border-sky-600' : 'border border-slate-400'} ${aid ? '' : 'bg-white/60'}`}
                 style={{ left: `${b.x}%`, top: `${b.y}%`, width: `${b.w}%`, height: `${b.h}%`, zIndex: b.z }}>
              {aid && <img src={`/api/v1/admin/assets/${aid}/file`} alt="" draggable={false} className={`pointer-events-none h-full w-full ${b.id === 'background' ? 'object-cover' : 'object-contain'}`} />}
              <span className="absolute left-0.5 top-0.5 rounded bg-black/50 px-1 text-[10px] text-white">
                {labels[b.id] || b.id}{s ? ` · ${t(s.scope === 'game' ? 'scopeGame' : s.scope === 'theme' ? 'scopeTheme' : 'scopeEra')}` : ''}</span>
              <span onPointerDown={(e) => down(e, i, 'size')} className="absolute bottom-0 right-0 h-3 w-3 cursor-se-resize bg-sky-600" />
            </div>); })}
      </div>
      <div className="text-xs text-slate-500">{t('sketchHint')}</div>
      {pick && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setPick(null)}>
          <div className="max-h-[90vh] w-[90vw] overflow-auto rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex items-center justify-between">
              <b>{t('pickFor', { slot: pick.name.zh_tw || pick.slot })}</b>
              <div className="flex gap-2">
                <button onClick={() => { onPick(pick, ''); setPick(null); }} className="rounded border px-3 py-1">{t('clear')}</button>
                <button onClick={() => setPick(null)} className="rounded border px-3 py-1">{t('close')}</button>
              </div>
            </div>
            <MediaBrowser onPick={(m: MediaItem) => { onPick(pick, m.id); setPick(null); }} />
          </div>
        </div>)}
    </div>
  );
}
