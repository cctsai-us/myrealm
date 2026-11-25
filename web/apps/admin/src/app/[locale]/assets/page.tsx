'use client';
// 女僕素材核准: pending list, enlarge, approve or reject with a note (approved files are kept forever).
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';

type Asset = { id: string; kind: string; status: string; maid_id?: string | null; mansion_id?: string | null;
               model?: string; created_at: number; review_note?: string | null; reviewed_at?: number | null };
const STATUSES = ['pending', 'approved', 'rejected'] as const;

export default function AssetsPage() {
  const t = useTranslations('assets');
  const [status, setStatus] = useState<(typeof STATUSES)[number]>('pending');   // list filter
  const [rows, setRows] = useState<Asset[]>([]);                                 // the list
  const [open, setOpen] = useState<Asset | null>(null);                          // enlarged asset
  const [note, setNote] = useState('');                                          // review note
  const [error, setError] = useState('');                                        // last API error

  const load = useCallback(() => {
    setError('');
    api<Asset[]>(`/assets?status=${status}&limit=200`).then(setRows).catch((e) => setError(e.message));
  }, [status]);
  useEffect(() => { load(); }, [load]);

  const review = (a: Asset, action: 'approve' | 'reject') => {
    if (action === 'reject' && !note.trim()) { setError(t('noteRequired')); return; }   // a rejection needs a reason
    api(`/assets/${a.id}/${action}`, { method: 'POST', body: JSON.stringify({ note: note.trim() || null }) })
      .then(() => { setOpen(null); setNote(''); load(); })
      .catch((e) => setError(e.message));
  };

  return (
    <div>
      <h1 className="mb-3 text-lg font-bold">{t('title')}</h1>
      <div className="mb-3 flex gap-2">
        {STATUSES.map((s) => (
          <button key={s} onClick={() => setStatus(s)}
                  className={`rounded px-3 py-1 text-sm ${s === status ? 'bg-slate-800 text-white' : 'bg-white border'}`}>
            {t(`status.${s}`)}
          </button>))}
        <span className="ml-auto text-sm text-slate-500">{t('count', { n: rows.length })}</span>
      </div>
      {error && <div className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
        {rows.map((a) => (
          <button key={a.id} onClick={() => { setOpen(a); setNote(''); }} className="rounded border bg-white p-1 text-left">
            <img src={`/api/v1/admin/assets/${a.id}/file`} alt="" loading="lazy" className="aspect-[1/2] w-full object-contain" />
            <div className="mt-1 truncate text-xs text-slate-500">{t(`kind.${a.kind}`)} · {new Date(a.created_at).toLocaleString()}</div>
          </button>))}
      </div>
      {rows.length === 0 && !error && <div className="text-sm text-slate-500">{t('empty')}</div>}

      {open && (
        <div className="fixed inset-0 flex bg-black/60 p-4" onClick={() => setOpen(null)}>
          <div className="m-auto flex max-h-full gap-4 rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            <img src={`/api/v1/admin/assets/${open.id}/file`} alt="" className="max-h-[85vh] object-contain" />
            <div className="w-64 space-y-2 text-sm">
              <div>{t(`kind.${open.kind}`)}</div>
              <div className="text-slate-500">{t(`status.${open.status}`)}{open.review_note ? `：${open.review_note}` : ''}</div>
              {open.status === 'pending' && <>
                <textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder={t('note')}
                          className="h-24 w-full rounded border p-2" />
                <button onClick={() => review(open, 'approve')} className="w-full rounded bg-emerald-600 py-2 text-white">{t('approve')}</button>
                <button onClick={() => review(open, 'reject')} className="w-full rounded bg-rose-600 py-2 text-white">{t('reject')}</button>
                <p className="text-xs text-slate-500">{t('approveForever')}</p>
              </>}
              <button onClick={() => setOpen(null)} className="w-full rounded border py-2">{t('close')}</button>
            </div>
          </div>
        </div>)}
    </div>
  );
}
