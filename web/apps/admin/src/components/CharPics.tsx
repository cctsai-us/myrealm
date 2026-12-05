'use client';
// One character's picture slots on the era characters page (owner 12-01): groups of slots named <prefix><group>_<pose>
// (07's variants, e.g. era_front, battle_won_l45, lv3_mask_battle_fight_r). Every button sends slot names to
// POST /eras/{code}/characters/{id}/render; the backend decides what it can draw and says why it skips a slot
// (need_front / no_api). Each picture: approve / reject (reason) / delete (not approved ones).
import { useState } from 'react';                                    // skipped slots of the last click
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { useJobs } from '@/components/useJobs';                      // progress of the jobs one click queued (every 10 s)

export type Pic = { id: string; variant: string; status: string; url: string; width: number; height: number; created_at: number; reviewed_at?: number | null; head?: { x: number; y: number; w: number; h: number } | null };   // head: 07's head box (shares)
export type Group = { key: string; poses: string[]; steps: string[][]; title?: string };   // title: a label not in the i18n file (a uniform's name)   // e.g. battle: poses front/l45/r45, steps [[front], [l45, r45]]
type Skip = { slot: string; code: string; message: string };         // a slot the backend did not queue, and why

export default function CharPics({ code, charId, prefix, groups, pics, reload, all, set }: {
  code: string; charId: string; prefix: string;                      // era, era.json id, '' or 'nomask_' / 'lv3_mask_'
  set?: number;                                                      // regular maids / rifts: picture set k (variant s{k}_…), owner 11-30
  groups: Group[]; pics: Pic[]; reload: () => void; all?: boolean }) {   // slots; pictures (newest first); read again; show "all"
  const t = useTranslations('chars');                                // labels
  const [skip, setSkip] = useState<Skip[]>([]);                      // why the last click skipped some slots
  const [sent, setSent] = useState<number | null>(null);             // owner 12-03: pictures the last click queued
  const [big, setBig] = useState<Pic | null>(null);                  // owner 12-01: click a picture to see it large, then approve / reject there
  const sp = set ? `s${set}_` : '';                                  // the set part of every shown variant
  const jobs = useJobs(`char.${code}.${charId}.${sp}${prefix}`, reload, () => reload());   // one progress line per character + mask set
  const pic = (v: string) => pics.find((p) => p.variant === v && p.status === 'approved') ?? pics.find((p) => p.variant === v);   // approved first, else newest
  const render = (slots: string[]) => api<{ queued: string[]; images: number; skipped: Skip[] }>(`/eras/${code}/characters/${charId}/render`, {
    method: 'POST', body: JSON.stringify(set ? { slots, set } : { slots }) })               // the backend works out each slot
    .then((r) => { setSkip(r.skipped ?? []); setSent(r.images ?? 0); jobs.start(r.queued); });   // follow the queued jobs; show the skipped ones
  const review = (p: Pic, ok: boolean) => {
    const note = ok ? '' : prompt(t('rejectWhy')) ?? '';             // a reason to reject
    if (!ok && !note.trim()) return;                                 // no reason: nothing happens
    api(`/assets/${p.id}/${ok ? 'approve' : 'reject'}`, { method: 'POST', body: JSON.stringify({ note }) }).then(() => { setBig(null); reload(); });
  };
  const remove = (p: Pic) => confirm(t('deleteConfirm')) && api(`/assets/${p.id}`, { method: 'DELETE' }).then(reload);
  const badge = (s: string) => (s === 'approved' ? 'bg-green-700' : s === 'rejected' ? 'bg-red-700' : 'bg-slate-500');   // status color
  const busy = !!jobs.batch;                                         // one batch at a time per character + mask set
  const btn = 'rounded bg-slate-800 px-2 py-0.5 text-xs text-white disabled:bg-slate-300';
  const label = (step: string[], g: Group) => (step.length === g.poses.length ? t('genGroup', { n: step.length })   // the whole group
    : step.map((s) => t(`pose.${s}`)).join('＋'));                   // e.g. 正面 / 左 45°＋右 45°
  const why = (v: string) => skip.find((s) => s.slot === v)?.message; // the backend's reason for this slot

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-xs">
        {all && <button disabled={busy} onClick={() => render(['all'])} className={btn}>{t('genAll')}</button>}   {/* every slot it can draw now */}
        {jobs.batch && <span className="text-slate-600">{t('progress', { left: jobs.batch.left, total: jobs.batch.ids.length })}</span>}
        {sent !== null && <span className="text-slate-800">{t('genResult', { n: sent })}{skip.length > 0 && `；${t('skipped')}${   // owner 12-03: check results of the last click
          Object.entries(skip.reduce<Record<string, number>>((n, k) => ({ ...n, [k.code]: (n[k.code] ?? 0) + 1 }), {}))   // slots per reason
            .map(([c, n]) => `${t.has(`res.${c}`) ? t(`res.${c}`) : c} ${n}`).join('、')}`}</span>}
        {[...new Set(skip.filter((k) => !groups.some((g) => g.poses.some((pose) => [`${prefix}${g.key}_${pose}`, `${sp}${prefix}${g.key}_${pose}`].includes(k.slot)))).map((k) => k.message))]
          .map((m) => <span key={m} className="text-amber-700">{m}</span>)}                {/* reasons not tied to one slot, e.g. "all" */}
      </div>
      <div className="flex flex-wrap gap-x-6 gap-y-3">{groups.map((g) => (   /* groups side by side, wrapping */
        <div key={g.key} className="space-y-1">
          <div className="flex items-center gap-2 text-sm font-semibold">{g.title ?? t(`grp.${g.key}`)}
            <button disabled={busy} onClick={() => render(g.poses.map((s) => `${sp}${prefix}${g.key}_${s}`))}   // owner 12-02: the whole group;
                    className={btn}>{label(g.poses, g)}</button>   {/* the backend skips approved / pending slots and draws the rest */}
          </div>
          <div className="flex flex-wrap gap-2">{g.poses.map((pose) => {
            const v = `${sp}${prefix}${g.key}_${pose}`; const p = pic(v); const w = why(v) ?? why(`${prefix}${g.key}_${pose}`);   // this slot, its picture, a skip reason
            return (
              <div key={v} className="w-32 space-y-1 rounded border bg-white p-1">
                {p ? <img src={`/api/v1/admin/assets/${p.id}/thumb?size=256&crop=fit`} alt={v} loading="lazy" onClick={() => setBig(p)} className="h-44 w-full cursor-zoom-in object-contain" />
                   : <div className="flex h-44 items-center justify-center bg-slate-100 text-xs text-slate-400">—</div>}
                <div className="flex items-center justify-between text-xs">
                  <span>{t(`pose.${pose}`)}</span>
                  {p && <span className={`rounded px-1 text-white ${badge(p.status)}`}>{t(`st.${p.status}`)}</span>}
                </div>
                {w && <div className="text-xs text-amber-700">{w}</div>}
                {p && <div className="flex gap-1 text-xs">
                  {p.status !== 'approved' && <button onClick={() => review(p, true)} className="rounded bg-green-400 px-1 text-white">{t('approve')}</button>}
                  {p.status !== 'rejected' && <button onClick={() => review(p, false)} className="rounded bg-orange-500 px-1 text-white">{t('reject')}</button>}
                  {p.status !== 'approved' && <button onClick={() => remove(p)} className="rounded bg-red-700 px-1 text-white">{t('delete')}</button>}
                </div>}
              </div>);
          })}</div>
        </div>))}
      </div>
      {big && <PicModal pic={big} onClose={() => setBig(null)} onReview={review} />}
    </div>
  );
}

export function PicModal({ pic, onClose, onReview }: { pic: Pic; onClose: () => void; onReview: (p: Pic, ok: boolean) => void }) {
  const t = useTranslations('chars');                                // labels
  const badge = pic.status === 'approved' ? 'bg-green-700' : pic.status === 'rejected' ? 'bg-red-700' : 'bg-slate-500';   // status color
  return (                                                           // the large view: approve / reject / close (owner 12-01)
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={onClose}>
      <div className="flex max-h-[95vh] flex-col items-center gap-2 rounded bg-white p-3" onClick={(x) => x.stopPropagation()}>
        <img src={pic.url} alt={pic.variant} className="max-h-[80vh] object-contain" />
        <div className="flex items-center gap-2 text-sm">
          <span className="font-mono text-xs text-slate-500">{pic.variant}</span>
          <span className={`rounded px-1 text-xs text-white ${badge}`}>{t(`st.${pic.status}`)}</span>
          {pic.status !== 'approved' && <button onClick={() => onReview(pic, true)} className="rounded bg-green-400 px-3 py-1 text-white">{t('approve')}</button>}
          {pic.status !== 'rejected' && <button onClick={() => onReview(pic, false)} className="rounded bg-orange-500 px-3 py-1 text-white">{t('reject')}</button>}
          <button onClick={onClose} className="rounded border px-3 py-1">{t('close')}</button>
        </div>
      </div>
    </div>
  );
}
