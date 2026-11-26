'use client';
// Drag a fixed-aspect crop frame over an image (spec 2-2: scene images to 1290×2796; figures: the chest-up square).
// The crop is saved in source pixels; the file itself is never changed.
import { useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import type { Img } from './AssetPicker';

export type Crop = { x: number; y: number; w: number; h: number };

export default function CropBox({ img, crop, aspect, onSave }: { img: Img; crop: Crop | null; aspect: number;
                                                                 onSave: (c: Crop) => void }) {
  const t = useTranslations('era');                              // labels
  const W = img.width ?? 1, H = img.height ?? 1;                     // source size
  const fit = (): Crop => {                                          // the biggest frame of this aspect, centred
    const w = Math.min(W, Math.round(H * aspect)), h = Math.round(w / aspect);
    return { x: Math.round((W - w) / 2), y: Math.round((H - h) / 2), w, h };
  };
  const [c, setC] = useState<Crop>(crop ?? fit());                   // current frame
  useEffect(() => setC(crop ?? fit()), [img.id, crop]);              // eslint-disable-line react-hooks/exhaustive-deps
  const box = useRef<HTMLDivElement>(null);                          // the shown image box
  const drag = useRef<{ mx: number; my: number; c: Crop; mode: 'move' | 'size' } | null>(null);   // drag start

  const scale = () => (box.current?.clientWidth ?? 1) / W;           // shown px per source px
  const down = (e: React.PointerEvent, mode: 'move' | 'size') => {   // start dragging
    e.stopPropagation(); (e.target as HTMLElement).setPointerCapture(e.pointerId);
    drag.current = { mx: e.clientX, my: e.clientY, c, mode };
  };
  const moveTo = (e: React.PointerEvent) => {                        // while dragging
    const d = drag.current; if (!d) return;                          // not dragging
    const dx = (e.clientX - d.mx) / scale(), dy = (e.clientY - d.my) / scale();   // in source px
    if (d.mode === 'move') {                                         // move inside the image
      setC({ ...d.c, x: Math.round(Math.min(Math.max(0, d.c.x + dx), W - d.c.w)),
                     y: Math.round(Math.min(Math.max(0, d.c.y + dy), H - d.c.h)) });
    } else {                                                         // resize from the corner, aspect kept
      const w = Math.round(Math.max(32, Math.min(d.c.w + dx, W - d.c.x, (H - d.c.y) * aspect)));
      setC({ ...d.c, w, h: Math.round(w / aspect) });
    }
  };
  const s = scale();                                                 // for drawing

  return (
    <div className="mt-2 space-y-1">
      <div ref={box} className="relative w-full max-w-xs select-none" onPointerMove={moveTo} onPointerUp={() => { drag.current = null; }}>
        <img src={img.url} alt="" className="block w-full" draggable={false} />
        <div onPointerDown={(e) => down(e, 'move')} className="absolute cursor-move border-2 border-amber-400 bg-amber-200/20"
             style={{ left: c.x * s, top: c.y * s, width: c.w * s, height: c.h * s }}>
          <div onPointerDown={(e) => down(e, 'size')} className="absolute -bottom-1.5 -right-1.5 h-3 w-3 cursor-nwse-resize bg-amber-500" />
        </div>
      </div>
      <div className="flex gap-2 text-xs">
        <span className="font-mono text-slate-500">{c.x},{c.y} {c.w}×{c.h}</span>
        <button onClick={() => onSave(c)} className="rounded bg-slate-800 px-2 text-white">{t('saveCrop')}</button>
      </div>
    </div>
  );
}
