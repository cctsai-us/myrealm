'use client';
// Pick an image for a site / page / figure: upload a PNG or JPEG (approved at once), or paste an asset id.
import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';

export type Img = { id: string; status: string; width: number | null; height: number | null; url: string };

export default function AssetPicker({ kind, value, onChange }: {
  kind: 'scene' | 'figure' | 'media'; value: Img | null; onChange: (assetId: string, img: Img) => void }) {   // + media (商城, owner 12-03)
  const t = useTranslations('era');                              // labels
  const [busy, setBusy] = useState(false);                           // uploading
  const [error, setError] = useState('');                            // last error
  const [pasted, setPasted] = useState('');                          // an asset id typed in

  const upload = async (f: File | undefined) => {                    // the chosen file
    if (!f) return;                                                  // nothing picked
    setBusy(true); setError('');                                     // start
    try {
      const b64 = await new Promise<string>((ok, bad) => {           // file -> base64
        const r = new FileReader();
        r.onload = () => ok(String(r.result).split(',')[1]);         // drop the data: prefix
        r.onerror = () => bad(r.error);
        r.readAsDataURL(f);
      });
      const a = await api<{ id: string; status: string; width: number; height: number }>('/assets/upload', {
        method: 'POST', body: JSON.stringify({ kind, filename: f.name, data_b64: b64 }) });   // stored + approved
      onChange(a.id, { ...a, url: `/api/v1/admin/assets/${a.id}/file` });   // tell the parent
    } catch (e) { setError((e as Error).message); }                  // API refusal
    finally { setBusy(false); }                                      // done
  };

  const usePasted = () => api<{ id: string; kind: string; status: string; width: number; height: number }>(`/assets/${pasted}`)
    .then((a) => a.kind === kind ? onChange(a.id, { ...a, url: `/api/v1/admin/assets/${a.id}/file` })
                                 : setError(t('wrongKind', { kind: a.kind })))   // only the right kind
    .catch((e) => setError(e.message));                              // unknown id

  return (
    <div className="space-y-1">
      {value ? <img src={value.url} alt="" className="max-h-48 rounded border" />
             : <div className="flex h-24 items-center justify-center rounded border border-dashed text-slate-400">{t('noImage')}</div>}
      {value && value.status !== 'approved' && <div className="text-xs text-amber-700">{t('notApproved')}</div>}
      <div className="flex flex-wrap gap-1 text-xs">
        <label className="cursor-pointer rounded border px-2 py-0.5">{busy ? t('uploading') : t('upload')}
          <input type="file" accept="image/png,image/jpeg" className="hidden" disabled={busy} onChange={(e) => upload(e.target.files?.[0])} />
        </label>
        <input value={pasted} onChange={(e) => setPasted(e.target.value)} placeholder={t('assetId')} className="w-40 rounded border px-1 font-mono" />
        <button onClick={usePasted} disabled={!pasted} className="rounded border px-2 disabled:opacity-40">{t('use')}</button>
      </div>
      {error && <div className="text-xs text-red-700">{error}</div>}
    </div>
  );
}
