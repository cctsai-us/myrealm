'use client';
// One Event page under review: its 9:16 scene picture (click = large view), status, last review, approve / reject with a reason.
import { useState } from 'react';                                    // modal + reason state
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API

export type Review = { note?: string; by?: string; at?: number } | null;            // era.json page.review
export type Pg = { id: string; kind: string; status?: string; review?: Review; scene?: { asset_id?: string | null } };
const btn = (off: boolean, on: string) =>                           // a review button: its colour, or grey when not usable
  `rounded px-3 py-1 text-sm ${off ? 'cursor-not-allowed bg-slate-300 text-slate-500' : `${on} text-white`}`;
const COLOR: Record<string, string> ={ approved: 'bg-green-700', rejected: 'bg-red-700', pending: 'bg-amber-600' };  // status badge

export default function PageReview({ code, page, onDone }: { code: string; page: Pg; onDone: () => void }) {
  const t = useTranslations('eraDetail');                            // labels
  const [open, setOpen] = useState(false);                           // large view shown
  const [reason, setReason] = useState('');                          // reject reason being typed
  const [err, setErr] = useState('');                                // API error (e.g. 退回要填原因)
  const id = page.scene?.asset_id;                                   // the processed picture, if any
  const src = id ? `/api/v1/admin/assets/${id}/file` : '';           // served by the API
  const st = page.status ?? 'pending';                               // draft (no picture) / pending / approved / rejected
  const send = (status: string, note = '') =>                        // one review call
    api(`/eras/${code}/pages/${page.id}/review`, { method: 'PUT', body: JSON.stringify({ status, note }) })
      .then(() => { setOpen(false); setReason(''); setErr(''); onDone(); })   // reload the page data
      .catch((e) => setErr(e.message));                              // show the API's message
  const badge = <span className={`rounded px-2 py-0.5 text-xs text-white ${COLOR[st] ?? 'bg-slate-500'}`}>{t(`st.${st}`)}</span>;
  return (
    <div className="space-y-1">
      <button onClick={() => id && setOpen(true)} className="block aspect-[9/16] w-40 overflow-hidden rounded border bg-slate-100">
        {id ? <img src={`/api/v1/admin/assets/${id}/thumb?size=400&crop=fit`} alt="" loading="lazy" className="h-full w-full object-cover" /> : <span className="text-xs text-slate-400">{t('noPicture')}</span>}
      </button>                                                      {/* thumbnail; click = large view */}
      <div className="flex items-center gap-2">{badge}{page.review?.note && <span className="text-xs text-red-700">{page.review.note}</span>}</div>
      {page.review?.at && <div className="text-xs text-slate-500">{page.review.by} · {new Date(page.review.at).toLocaleString()}</div>}   {/* who / when */}
      {id && <div className="flex gap-2">                            {/* owner 11-29: 2 buttons on every scene; the current one greyed */}
        <button onClick={() => send('approved')} disabled={st === 'approved'} className={btn(st === 'approved', 'bg-green-700')}>{t('approve')}</button>
        <button onClick={() => setOpen(true)} disabled={st === 'rejected'} className={btn(st === 'rejected', 'bg-red-700')}>{t('reject')}</button>   {/* reason in the large view */}
      </div>}
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setOpen(false)}>
          <div className="flex max-h-[95vh] gap-4 rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>   {/* clicks inside stay */}
            <img src={src} alt="" className="aspect-[9/16] max-h-[90vh] object-contain" />                     {/* large 9:16 */}
            <div className="flex w-64 flex-col gap-2">
              <div>{badge}</div>                                     {/* current status */}
              {page.review?.at && <div className="text-xs text-slate-500">{page.review.by} · {new Date(page.review.at).toLocaleString()}</div>}
              <button onClick={() => send('approved')} disabled={st === 'approved'} className={btn(st === 'approved', 'bg-green-700')}>{t('approve')}</button>
              <textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder={t('reason')} rows={3} autoFocus
                        disabled={st === 'rejected'} className="rounded border px-2 py-1 disabled:bg-slate-100" />
              <button onClick={() => send('rejected', reason)} disabled={st === 'rejected' || !reason.trim()}
                      className={btn(st === 'rejected' || !reason.trim(), 'bg-red-700')}>{t('reject')}</button>   {/* reason required */}
              {err && <div className="text-xs text-red-700">{err}</div>}
              <button onClick={() => setOpen(false)} className="mt-auto rounded border px-3 py-1">{t('close')}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
