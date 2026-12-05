'use client';                                                        // admin page runs in the browser
// 誰有姿勢圖 (owner 11-29, custom tab): one row per maid that has pose pictures; one cell per pose set x angle
// (variant <set>_<yaw>), showing the newest picture of that variant with its review status (approved / pending / rejected).
import { useCallback, useEffect, useMemo, useState } from 'react';  // state, load once
import { useLocale, useTranslations } from 'next-intl';             // ui text, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import MaidGallery from '@/components/MaidGallery';                  // the pop-up with approve / reject (as the edit tab)

type Asset = { id: string; kind: string; status: string; variant?: string | null; maid_id?: string | null; created_at: number };
type Maid = { id: string; registry_no: string; default_name?: string | null };
type PoseSet = { code: string; name: Record<string, string>; yaws: number[] };
const BADGE: Record<string, string> = { approved: 'bg-emerald-600', pending: 'bg-amber-500', rejected: 'bg-rose-600' };   // status colours

export default function PoseStatus({ refresh }: { refresh?: number }) {   // refresh: bump to reload (after a run)
  const t = useTranslations('assets.poseStatus');                    // texts of this block
  const ts = useTranslations('assets');                              // status names (assets.status.*)
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw
  const [pics, setPics] = useState<Asset[]>([]);                     // every pose picture
  const [maids, setMaids] = useState<Record<string, Maid>>({});      // pool by id (names)
  const [sets, setSets] = useState<PoseSet[]>([]);                   // stand / fight
  const [err, setErr] = useState('');
  const [gallery, setGallery] = useState<{ maid: string; start: number } | null>(null);   // open pop-up: maid + first picture

  const load = useCallback(() => {                                   // pictures, maids, sets
    api<Asset[]>('/maids/global/pictures').then((xs) => setPics(xs.filter((a) => a.kind === 'full_body' && a.variant))).catch((e) => setErr(e.message));   // owner 12-04: no cap
    api<Maid[]>('/maids?limit=2000').then((ms) => setMaids(Object.fromEntries(ms.map((m) => [m.id, m])))).catch((e) => setErr(e.message));
    api<PoseSet[]>('/pose-sets').then(setSets).catch((e) => setErr(e.message));
  }, []);
  useEffect(() => { load(); }, [load, refresh]);

  const cols = useMemo(() => sets.flatMap((s) => s.yaws.map((y) => ({ set: s, yaw: y, v: `${s.code}_${y}` }))), [sets]);   // every variant
  const rows = useMemo(() => {                                       // maid -> variant -> newest picture
    const g: Record<string, Record<string, Asset>> = {};
    for (const a of pics) {
      const m = (g[a.maid_id as string] ||= {});
      if (!m[a.variant as string] || a.created_at > m[a.variant as string].created_at) m[a.variant as string] = a;
    }
    return Object.entries(g).sort(([a], [b]) => (maids[a]?.default_name || a).localeCompare(maids[b]?.default_name || b));
  }, [pics, maids]);

  const items = (mid: string) => cols.map((c) => rows.find(([m]) => m === mid)?.[1][c.v]).filter(Boolean) as Asset[];   // her pictures, column order
  const review = async (id: string, action: 'approve' | 'reject') => {   // approve / reject one picture (a reason is needed to reject)
    const note = action === 'reject' ? window.prompt(ts('note'))?.trim() : '';
    if (action === 'reject' && !note) return;                        // cancelled or empty: nothing sent
    await api(`/assets/${id}/${action}`, { method: 'POST', body: JSON.stringify({ note: note || null }) }).catch((e) => setErr(e.message));
    load();                                                          // the cells and the pop-up update
  };
  const open = gallery ? items(gallery.maid) : [];

  return (
    <div className="mb-3 rounded border bg-white p-3 text-sm">
      <div className="mb-2 flex items-center gap-3">
        <span className="font-medium">{t('title')}</span>               {/* 誰有姿勢圖 */}
        <span className="text-slate-500">{t('hint')}</span>
        <button className="rounded border px-2" onClick={load}>{t('reload')}</button>
      </div>
      {err && <div className="text-red-700">{err}</div>}
      {rows.length === 0 ? <div className="text-slate-500">{t('none')}</div> : (
        <table className="w-auto">
          <thead className="text-left text-slate-500">
            <tr>
              <th className="border-b p-2">{t('maid')}</th>
              {cols.map((c) => <th key={c.v} className="border-b p-2 text-center">{c.set.name[lang] || c.set.code}<br />{c.yaw > 0 ? `+${c.yaw}` : c.yaw}°</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map(([mid, byV]) => (
              <tr key={mid} className="border-b">
                <td className="p-2">{maids[mid]?.default_name || '—'}<div className="font-mono text-xs text-slate-400">{maids[mid]?.registry_no}</div></td>
                {cols.map((c) => {
                  const a = byV[c.v];
                  return (
                    <td key={c.v} className="p-1 text-center">
                      {a ? (
                        <button onClick={() => setGallery({ maid: mid, start: Math.max(0, items(mid).findIndex((x) => x.id === a.id)) })} className="relative inline-block">
                          <img src={`/api/v1/admin/assets/${a.id}/thumb?size=160&crop=fit`} alt="" loading="lazy" className="h-20 w-14 rounded border object-cover object-top" />
                          <span className={`absolute bottom-0 left-0 right-0 rounded-b px-1 text-[10px] text-white ${BADGE[a.status] || 'bg-slate-500'}`}>
                            {ts(`status.${a.status}`)}</span>
                        </button>) : <span className="text-slate-300">—</span>}
                    </td>);
                })}
              </tr>))}
          </tbody>
        </table>)}
      {gallery && open.length > 0 && (
        <MaidGallery items={open} start={Math.min(gallery.start, open.length - 1)}   // her pose pictures, the clicked one first
                     title={maids[gallery.maid]?.default_name || maids[gallery.maid]?.registry_no || ''}
                     labels={{ approve: ts('approve'), reject: ts('reject') }}
                     onReview={review} onClose={() => setGallery(null)} />)}
    </div>
  );
}
