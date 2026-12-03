'use client';
// 素材庫 browser: folders, kind filter, search, thumbnail grid. With onPick it is the picker (click = choose);
// without, a click opens the item large with its prompt and source.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Pager, { pageOf, usePageSize } from '@/components/Pager';

export type MediaItem = { id: string; kind: string; url: string; thumb: string | null; width: number | null; height: number | null;
                          prompt: string | null; model: string | null; folder: string; source: Record<string, unknown>; created_at: number };

export default function MediaBrowser({ onPick, reload = 0, onFolder }: { onPick?: (m: MediaItem) => void; reload?: number; onFolder?: (f: string) => void }) {
  const t = useTranslations('media');
  const [folders, setFolders] = useState<{ folder: string; count: number }[]>([]);
  const [folder, setFolder] = useState('');                          // '' = every folder
  const [kind, setKind] = useState('media');                         // media / model3d / ''
  const [q, setQ] = useState('');                                    // words in the prompt
  const [items, setItems] = useState<MediaItem[]>([]);
  const [open, setOpen] = useState<MediaItem | null>(null);          // the large view (browse mode)
  const [err, setErr] = useState('');
  const size = usePageSize();
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [folder, kind, q]);
  useEffect(() => { onFolder?.(folder); }, [folder]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { api<{ folder: string; count: number }[]>('/media/folders').then(setFolders).catch((e) => setErr(e.message)); }, [reload]);
  useEffect(() => {
    const p = new URLSearchParams({ limit: '500' });
    if (folder) p.set('folder', folder);
    if (kind) p.set('kind', kind);
    if (q) p.set('q', q);
    api<MediaItem[]>(`/media?${p}`).then(setItems).catch((e) => setErr(e.message));
  }, [folder, kind, q, reload]);

  const img = (m: MediaItem) => (m.kind === 'model3d' ? m.thumb : m.url);   // 3D: its thumbnail
  return (
    <div className="flex gap-3 text-sm">
      <div className="w-44 shrink-0 space-y-1">                        {/* folders */}
        <button onClick={() => setFolder('')} className={`block w-full rounded px-2 py-1 text-left ${folder === '' ? 'bg-slate-800 text-white' : 'hover:bg-slate-100'}`}>{t('all')}</button>
        {folders.map((f) => (
          <button key={f.folder} onClick={() => setFolder(f.folder)}
                  className={`block w-full rounded px-2 py-1 text-left ${folder === f.folder ? 'bg-slate-800 text-white' : 'hover:bg-slate-100'}`}>
            {f.folder || '—'} ({f.count})</button>))}
      </div>
      <div className="flex-1">
        <div className="mb-2 flex gap-2">
          <select value={kind} onChange={(e) => setKind(e.target.value)} className="rounded border px-2 py-1">
            <option value="media">{t('images')}</option><option value="model3d">{t('models')}</option><option value="">{t('all')}</option></select>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('search')} className="w-72 rounded border px-2 py-1" />
          <span className="self-center text-slate-500">{items.length}</span>
        </div>
        {err && <div className="text-rose-600">{err}</div>}
        <div className="grid grid-cols-[repeat(auto-fill,minmax(120px,1fr))] gap-2">
          {pageOf(items, page, size).map((m) => (
            <button key={m.id} onClick={() => (onPick ? onPick(m) : setOpen(m))} title={m.prompt ?? ''}
                    className="overflow-hidden rounded border bg-slate-50 text-left hover:ring-2 hover:ring-sky-600">
              {img(m) ? <img src={m.kind === 'model3d' ? img(m)! : `/api/v1/admin/assets/${m.id}/thumb?size=256&crop=fit`} alt="" loading="lazy" className="h-32 w-full object-contain" /> : <div className="h-32" />}
              <div className="truncate px-1 text-xs text-slate-600">{m.kind === 'model3d' ? '3D · ' : ''}{m.width ? `${m.width}×${m.height}` : ''} {m.prompt ?? ''}</div>
            </button>))}
        </div>
        <Pager page={page} size={size} total={items.length} onPage={setPage} />
      </div>
      {open && (                                                       // large view
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setOpen(null)}>
          <div className="flex max-h-[90vh] max-w-[90vw] gap-4 rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            {img(open) && <img src={img(open)!} alt="" className="max-h-[80vh] max-w-[55vw] object-contain" />}
            <div className="w-96 space-y-2 overflow-auto text-xs">
              <div className="font-mono">{open.id}</div>
              <div>{open.kind} · {open.width ? `${open.width}×${open.height}` : ''} · {open.folder}</div>
              {open.kind === 'model3d' && <a className="text-sky-700 underline" href={open.url}>{t('download')}</a>}
              <div className="whitespace-pre-wrap">{open.prompt}</div>
              <pre className="rounded bg-slate-50 p-2">{JSON.stringify(open.source, null, 1)}</pre>
              <button onClick={() => setOpen(null)} className="rounded border px-3 py-1">{t('close')}</button>
            </div>
          </div>
        </div>)}
    </div>
  );
}
