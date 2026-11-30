'use client';
// 素材庫: every picture and 3D model of the pool, by folder; upload a picture (folder uploads); the meshy folder pulls the
// latest Meshy inventory when opened (or 同步 Meshy).
import { useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import MediaBrowser from '@/components/MediaBrowser';

export default function MediaPage() {
  const t = useTranslations('media');
  const [msg, setMsg] = useState('');
  const [reload, setReload] = useState(0);                           // bump = read the pool again

  const synced = useRef(false);                                      // the meshy folder syncs once per page open
  const syncMeshy = async () => {                                    // Meshy API -> ai-02 (background) -> the pool (owner 11-29)
    setMsg(t('syncing'));
    try {
      await api('/media/sync/meshy', { method: 'POST' });
      let st: { running: boolean; new: number; error: string | null };
      do { await new Promise((ok) => setTimeout(ok, 5000)); st = await api('/media/sync/meshy'); } while (st.running);   // every 5 s
      if (st.error) { setMsg(t('syncFailed', { e: st.error })); return; }
      const r = await api<{ added: number; already: number }>('/media/import/meshy', { method: 'POST' });   // register the new files
      setMsg(t('synced', { n: st.new, added: r.added })); setReload((x) => x + 1);
    } catch (e) { setMsg((e as Error).message); }
  };
  const onFolder = (f: string) => { if (f.startsWith('meshy') && !synced.current) { synced.current = true; syncMeshy(); } };
  const upload = async (f: File | undefined) => {
    if (!f) return;
    const b64 = btoa(new Uint8Array(await f.arrayBuffer()).reduce((s, c) => s + String.fromCharCode(c), ''));   // base64 body
    try { await api('/assets/upload', { method: 'POST', body: JSON.stringify({ kind: 'media', filename: f.name, data_b64: b64 }) }); setMsg(t('uploaded')); setReload((x) => x + 1); }
    catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <Breadcrumbs items={[{ label: t('title') }]} />
        <div className="flex gap-2 text-sm">
          <label className="cursor-pointer rounded border bg-white px-3 py-1">{t('upload')}
            <input type="file" accept="image/png,image/jpeg" className="hidden" onChange={(e) => upload(e.target.files?.[0])} /></label>
          <button onClick={syncMeshy} className="rounded bg-slate-800 px-3 py-1 text-white">{t('syncMeshy')}</button>
        </div>
      </div>
      {msg && <div className="rounded bg-slate-100 p-2 text-sm">{msg}</div>}
      <MediaBrowser reload={reload} onFolder={onFolder} />
    </div>
  );
}
