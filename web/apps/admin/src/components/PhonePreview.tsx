'use client';
// Phone preview of an event's swipe pages as the player would see them (spec 2-4): the scene with its crop, the
// narrative, figures as their chest-up crop, and on the thief page the maid
// slot and the 派女僕・任務經費 button.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import type { Img } from './AssetPicker';
import type { Crop } from './CropBox';

type T = { zh?: string | null; en?: string | null };
type Page = { kind: 'time_place' | 'history' | 'thief'; image: Img | null; scene_crop: Crop | null; figure_ids: string[]; narrative: T };
export type Fig = { id: string; name: T; full: Img | null; bust_crop: Crop | null };

function Cropped({ img, crop, className }: { img: Img; crop: Crop | null; className: string }) {
  const W = img.width ?? 1, H = img.height ?? 1;                     // source size
  const c = crop ?? { x: 0, y: 0, w: W, h: H };                      // whole image if no crop
  return (
    <div className={`relative overflow-hidden ${className}`} style={{ aspectRatio: `${c.w} / ${c.h}` }}>
      <img src={img.url} alt="" className="absolute max-w-none"
           style={{ width: `${(W / c.w) * 100}%`, left: `${(-c.x / c.w) * 100}%`, top: `${(-c.y / c.h) * 100}%` }} />
    </div>                                                           // the crop window
  );
}

export default function PhonePreview({ pages, figs, onClose }: { pages: Page[]; figs: Fig[]; onClose: () => void }) {
  const t = useTranslations('era');                                  // labels
  const [i, setI] = useState(0);                                     // current page
  const p = pages[i];                                                // shown page
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="relative w-[320px] overflow-hidden rounded-[2rem] border-8 border-black bg-black text-white"
           style={{ aspectRatio: '1290 / 2796' }} onClick={(e) => e.stopPropagation()}>
        {p?.image && <Cropped img={p.image} crop={p.scene_crop} className="absolute inset-0 w-full" />}
        <div className="absolute inset-x-0 bottom-0 space-y-2 bg-gradient-to-t from-black/90 to-transparent p-4 text-sm">
          {p?.kind === 'history' && <div className="flex gap-2">
            {p.figure_ids.map((c) => { const g = figs.find((f) => f.id === c); return g?.full
              ? <div key={c} className="w-16 text-center text-[10px]"><Cropped img={g.full} crop={g.bust_crop} className="w-16 rounded-full" />{g.name.zh}</div>
              : <div key={c} className="text-[10px]">{g?.name.zh ?? c}</div>; })}
          </div>}
          <div className="whitespace-pre-wrap">{p?.narrative.zh}</div>
          {p?.kind === 'thief' && <>
            <div className="flex h-16 items-center justify-center rounded border border-dashed">{t('maidSlot')}</div>
            <div className="rounded bg-amber-600 py-2 text-center font-bold">{t('sendMaid')}</div>
          </>}
        </div>
        <div className="absolute inset-x-0 top-2 flex justify-center gap-1">
          {pages.map((_, j) => <span key={j} className={`h-1.5 w-1.5 rounded-full ${j === i ? 'bg-white' : 'bg-white/40'}`} />)}
        </div>
        <button disabled={i === 0} onClick={() => setI(i - 1)} className="absolute left-0 top-1/2 px-2 text-2xl disabled:opacity-20">‹</button>
        <button disabled={i >= pages.length - 1} onClick={() => setI(i + 1)} className="absolute right-0 top-1/2 px-2 text-2xl disabled:opacity-20">›</button>
      </div>
    </div>
  );
}
