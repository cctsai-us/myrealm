'use client';
// 大頭照產女僕 (owner 12-02, v4 flow): upload a real person's photo -> the backend checks it (one clear adult woman),
// makes 1) a new maid (as 產非時代女僕) and 2) puts the photo's face + hair on her first picture. Both pictures are
// reviewed in her own gallery on this page, as every other new maid.
import { useState } from 'react';                                    // state
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { JobBar, useJobs } from '@/components/useJobs';              // progress by job id, survives a refresh

export default function HeadshotBox({ reload }: { reload: () => void }) {   // reload: the page's maid list
  const t = useTranslations('headshot');                             // labels
  const [photo, setPhoto] = useState('');                            // ref_path of the uploaded photo
  const [name, setName] = useState('');                              // its file name, shown
  const [busy, setBusy] = useState(false);                           // the photo check takes ~1 min
  const [msg, setMsg] = useState('');                                // result / error
  const jobs = useJobs('headshot', reload, () => { reload(); setMsg(t('done')); });   // her pictures, then reload the list
  const upload = async (f: File) => {                                // photo -> the existing uploads route (as uniform photos)
    const bytes = new Uint8Array(await f.arrayBuffer());             // the file
    let bin = ''; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));   // in chunks
    const r = await api<{ ref_path: string }>('/uploads', { method: 'POST', body: JSON.stringify({ filename: f.name, data_b64: btoa(bin) }) });
    setPhoto(r.ref_path); setName(f.name); setMsg('');               // ready to generate
  };
  const gen = async () => {                                          // check the photo, make the maid, queue her pictures
    setBusy(true); setMsg(t('checking'));
    try {
      const r = await api<{ maids: string[]; queued: string[] }>('/maids/headshot', { method: 'POST', body: JSON.stringify({ photo_path: photo }) });
      jobs.start(r.queued); setMsg(t('made', { id: r.maids[0].slice(0, 8) })); reload();   // the new maid shows in the list
    } catch (e) { setMsg((e as Error).message); }                    // e.g. 照片要是一位清楚的成年女性
    setBusy(false);
  };
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2 rounded border bg-white p-3 text-sm">
      <span className="font-medium">{t('title')}</span>
      <label className="cursor-pointer rounded border px-2 py-1">{name || t('pick')}
        <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden"
               onChange={(e) => e.target.files?.[0] && upload(e.target.files[0]).catch((x) => setMsg((x as Error).message))} /></label>
      <button disabled={!photo || busy || !!jobs.batch} onClick={gen} className="rounded bg-slate-800 px-3 py-1 text-white disabled:bg-slate-300">{t('gen')}</button>
      {jobs.batch && <JobBar b={jobs.batch} label={(d, n) => t('progress', { d, n })} />}
      {msg && <span className="text-slate-600">{msg}</span>}
    </div>
  );
}
