'use client';                                                        // Embla needs the browser
// One maid's pictures in a pop-up: a large Embla carousel (as 0050tech NewsCarousel, owner: no home-made slider),
// approve / reject buttons on the top-right corner of the large picture (that picture only), and every picture as
// a thumbnail below; click a thumbnail to jump to it.
import { useEffect, useState } from 'react';                        // selection sync
import useEmblaCarousel from 'embla-carousel-react';                // the carousel (embla-carousel-react 8.6.0)

export type GalleryItem = { id: string; status: string; style?: string | null };   // one picture

export default function MaidGallery({ items, start, title, labels, onReview, onClose }: {   // props
  items: GalleryItem[]; start: number; title: string;              // pictures, first one, header
  labels: { approve: string; reject: string };                       // button texts from the page
  onReview: (id: string, action: 'approve' | 'reject') => void;      // the page asks for a note and calls the API
  onClose: () => void;                                               // close the pop-up
}) {
  const [ref, api] = useEmblaCarousel({ startIndex: start, loop: false });   // one slide per view
  const [at, setAt] = useState(start);                               // the picture shown now
  useEffect(() => {                                                  // keep `at` in step with Embla
    if (!api) return;                                                // not ready yet
    const sync = () => setAt(api.selectedScrollSnap());              // current slide
    sync(); api.on('select', sync).on('reInit', sync);               // on every change
    return () => { api.off('select', sync).off('reInit', sync); };   // clean up
  }, [api]);
  const cur = items[at];                                             // the picture the buttons act on
  const src = (id: string) => `/api/v1/admin/assets/${id}/file`;     // admin file route (any status)
  const arrow = 'h-10 w-10 rounded-full border border-slate-300 bg-white text-xl';   // ‹ › × buttons
  return (
    <div className="fixed inset-0 z-50 flex bg-black/60 p-4" onClick={onClose}>   {/* backdrop closes */}
      <div className="m-auto flex max-h-full w-full max-w-3xl flex-col gap-3 rounded bg-white p-4"
           onClick={(e) => e.stopPropagation()}>                    {/* clicks inside stay inside */}
        <div className="flex items-center justify-between">        {/* header */}
          <span className="font-bold">{title}　{at + 1} / {items.length}</span>   {/* who, which picture */}
          <div className="flex gap-2">                               {/* controls */}
            <button type="button" aria-label="prev" onClick={() => api?.scrollPrev()} className={arrow}>‹</button>
            <button type="button" aria-label="next" onClick={() => api?.scrollNext()} className={arrow}>›</button>
            <button type="button" aria-label="close" onClick={onClose} className={arrow}>×</button>
          </div>
        </div>
        <div className="relative">                                   {/* the large picture + its corner buttons */}
          <div ref={ref} className="overflow-hidden">                {/* Embla viewport */}
            <div className="flex">                                   {/* Embla container */}
              {items.map((a) => (
                <div key={a.id} className="flex shrink-0 basis-full justify-center">   {/* one slide = full width */}
                  <img src={src(a.id)} alt="" className="max-h-[65vh] object-contain" />   {/* the picture */}
                </div>))}
            </div>
          </div>
          {cur && (
            <div className="absolute right-2 top-2 flex gap-2">     {/* top-right corner: this picture only */}
              {cur.status !== 'approved' && (
                <button type="button" onClick={() => onReview(cur.id, 'approve')}
                        className="rounded bg-emerald-600 px-3 py-1.5 text-sm text-white shadow">{labels.approve}</button>)}
              {cur.status !== 'rejected' && (
                <button type="button" onClick={() => onReview(cur.id, 'reject')}
                        className="rounded bg-rose-600 px-3 py-1.5 text-sm text-white shadow">{labels.reject}</button>)}
            </div>)}
        </div>
        <div className="flex gap-2 overflow-x-auto">                 {/* thumbnails, all of them */}
          {items.map((a, i) => (
            <button key={a.id} type="button" onClick={() => api?.scrollTo(i)}   // jump to it
                    className={`relative h-24 w-16 shrink-0 overflow-hidden rounded border-2 ${i === at ? 'border-sky-600' : 'border-transparent'}`}>
              <img src={`/api/v1/admin/assets/${a.id}/thumb?size=320&crop=fit`} alt="" loading="lazy" className="h-full w-full object-cover object-top" />   {/* small */}
              <span className={`absolute bottom-0 left-0 right-0 text-[10px] text-white ${a.status === 'approved' ? 'bg-emerald-600' : a.status === 'rejected' ? 'bg-rose-600' : 'bg-slate-500'}`}>
                {a.status}                                           {/* approved / rejected / pending */}
              </span>
            </button>))}
        </div>
      </div>
    </div>
  );
}
